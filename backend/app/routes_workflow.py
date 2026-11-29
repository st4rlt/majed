"""Tasks + declarations workflow (docs/MAJED_contract.md, "Declaration state machine").

Only the moves of the table are allowed (anything else -> 409). Each move is an audit row
"declaration.<action>" with {from, to, comment}: that is the declaration history.
A submitted declaration never closes a milestone; only APPROVED does. The AI writes drafts only.
"""
import logging
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from agent import analysis
from agent.llm import llm_ready
from app.api_utils import Paging, get_or_404, paginate, snapshot
from app.audit import audit
from app.auth import TASK_ROLES, current_user, require_role
from app.clock import today
from app.config import get_settings
from app.db import get_db
from app.enums import (AlertStatus, DecisionKind, DeclarationStatus as S, MilestoneStatus, Priority, ReportVerdict,
                       Role, TaskStatus)
from app.models import (AiAnalysis, Alert, Attachment, Decision, Declaration, Milestone, Project, Report, Task,
                        Tender, User)
from app.serializers import ai_out, declaration_detail, declaration_out, rule_out, task_out

log = logging.getLogger(__name__)
router = APIRouter()

ENTITY_MODELS = {"tender": Tender, "project": Project, "declaration": Declaration, "milestone": Milestone}
TASK_FIELDS = ["entity_type", "entity_id", "title", "assigned_to", "priority", "due_date", "status", "result"]
FINISHED = {S.REJECTED, S.APPROVED, S.PUBLISHED}


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------- tasks ----------


class TaskIn(BaseModel):
    entity_type: str
    entity_id: int
    assigned_to: int
    title: Optional[str] = Field(default=None, min_length=3, max_length=300)
    priority: Priority = Priority.MEDIUM
    due_date: Optional[date] = None
    instructions: Optional[str] = Field(default=None, max_length=4000)


class TaskPatch(BaseModel):
    status: Optional[TaskStatus] = None
    result: Optional[str] = Field(default=None, max_length=4000)


def _agent(db: Session, user_id: int) -> User:
    u = db.get(User, user_id)
    if u is None or not u.active or u.role != Role.AGENT_AFI:
        raise HTTPException(422, detail="La tâche doit être confiée à un agent AFI actif")
    return u


@router.get("/tasks")
def list_tasks(mine: bool = False, status: Optional[TaskStatus] = None, paging: Paging = Depends(),
               db: Session = Depends(get_db), user: User = Depends(require_role(*TASK_ROLES))) -> dict:
    stmt = select(Task)
    if mine or user.role == Role.AGENT_AFI:  # an agent only sees their own tasks
        stmt = stmt.where(Task.assigned_to == user.id)
    if status:
        stmt = stmt.where(Task.status == status)
    return paginate(db, stmt.order_by(Task.due_date.is_(None), Task.due_date, Task.id), paging,
                    lambda t: task_out(db, t))


@router.post("/tasks", status_code=201)
def create_task(body: TaskIn, db: Session = Depends(get_db),
                user: User = Depends(require_role(Role.ADMIN_DG))) -> dict:
    model = ENTITY_MODELS.get(body.entity_type)
    if model is None:
        raise HTTPException(422, detail=f"entity_type doit être l'un de {sorted(ENTITY_MODELS)}")
    entity = get_or_404(db, model, body.entity_id, "Élément")
    agent = _agent(db, body.assigned_to)
    title = body.title
    if isinstance(entity, Declaration):
        if entity.status in FINISHED:
            raise HTTPException(409, detail="Déclaration déjà clôturée")
        if entity.submitted_by == agent.id:  # separation of duties
            raise HTTPException(422, detail="L'agent qui a déposé la déclaration ne peut pas la vérifier")
        before = {"assigned_to": entity.assigned_to}
        entity.assigned_to = agent.id
        audit(db, user.id, "declaration.assign", "declaration", entity.id, before=before,
              after={"assigned_to": agent.id})
        title = title or f"Vérifier la déclaration n° {entity.id}"
    t = Task(entity_type=body.entity_type, entity_id=body.entity_id, title=title or f"Suivi {body.entity_type} "
             f"n° {body.entity_id}", instructions=body.instructions, assigned_to=agent.id, assigned_by=user.id,
             priority=body.priority, due_date=body.due_date)
    db.add(t)
    db.flush()
    audit(db, user.id, "task.create", "task", t.id, after=snapshot(t, TASK_FIELDS))
    db.commit()
    return task_out(db, t)


@router.patch("/tasks/{task_id}")
def update_task(task_id: int, body: TaskPatch, db: Session = Depends(get_db),
                user: User = Depends(require_role(Role.ADMIN_DG, Role.AGENT_AFI))) -> dict:
    t = get_or_404(db, Task, task_id, "Tâche")
    if user.role == Role.AGENT_AFI and t.assigned_to != user.id:
        raise HTTPException(403, detail="Tâche non assignée à vous")
    values = body.model_dump(exclude_unset=True, exclude_none=True)
    before = snapshot(t, list(values))
    for k, v in values.items():
        setattr(t, k, v)
    audit(db, user.id, "task.update", "task", t.id, before=before, after=snapshot(t, list(values)))
    db.commit()
    return task_out(db, t)


# ---------- declarations ----------


class AttachmentIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    ref: Optional[str] = Field(default=None, max_length=300)


class DeclarationIn(BaseModel):
    milestone_id: int
    description: str = Field(min_length=5, max_length=8000)
    attachments: list[AttachmentIn] = Field(default_factory=list, max_length=30)


class ComplementIn(BaseModel):
    description: str = Field(min_length=5, max_length=8000)
    attachments: list[AttachmentIn] = Field(default_factory=list, max_length=30)


class ReportIn(BaseModel):
    verdict: ReportVerdict
    observations: str = Field(min_length=5, max_length=8000)
    missing: list[str] = Field(default_factory=list, max_length=30)


class DecisionIn(BaseModel):
    decision: DecisionKind
    comment: str = Field(default="", max_length=4000)


def _can_see(user: User, d: Declaration) -> bool:
    return user.role != Role.AGENT_AFI or user.id in (d.assigned_to, d.submitted_by)


def _visible(db: Session, decl_id: int, user: User) -> Declaration:
    d = get_or_404(db, Declaration, decl_id, "Déclaration")
    if not _can_see(user, d):
        raise HTTPException(404, detail="Déclaration introuvable")  # do not reveal it exists
    return d


def _assigned(db: Session, decl_id: int, user: User) -> Declaration:
    d = get_or_404(db, Declaration, decl_id, "Déclaration")
    if d.assigned_to != user.id:
        raise HTTPException(403, detail="Déclaration non assignée à vous")
    return d


def _move(db: Session, d: Declaration, allowed_from: set[S], to: S, user: User, action: str,
          comment: Optional[str] = None) -> None:
    if d.status not in allowed_from:
        raise HTTPException(409, detail=f"Action impossible : la déclaration est {d.status.value}")
    old = d.status
    d.status = to
    audit(db, user.id, f"declaration.{action}", "declaration", d.id, before={"status": old.value},
          after={"from": old.value, "to": to.value, "comment": comment})


@router.post("/declarations", status_code=201)
def submit(body: DeclarationIn, db: Session = Depends(get_db),
           user: User = Depends(require_role(Role.AGENT_AFI, Role.SUPER_ADMIN))) -> dict:
    m = get_or_404(db, Milestone, body.milestone_id, "Jalon")
    if m.project_id is None:
        raise HTTPException(422, detail="Ce jalon n'appartient à aucun projet")
    if m.status != MilestoneStatus.OPEN:
        raise HTTPException(409, detail="Jalon déjà clôturé")
    busy = db.scalar(select(Declaration.id).where(Declaration.milestone_id == m.id,
                                                  Declaration.status != S.REJECTED))
    if busy is not None:
        raise HTTPException(409, detail=f"Une déclaration est déjà en cours pour ce jalon (n° {busy})")
    d = Declaration(project_id=m.project_id, milestone_id=m.id, description=body.description,
                    submitted_by=user.id, status=S.SUBMITTED,
                    attachments=[Attachment(name=a.name, ref=a.ref) for a in body.attachments])
    db.add(d)
    db.flush()
    audit(db, user.id, "declaration.submit", "declaration", d.id,
          after={"from": None, "to": S.SUBMITTED.value, "milestone_id": m.id,
                 "attachments": [a.name for a in body.attachments]})
    db.commit()
    return declaration_out(db, d)


@router.get("/declarations")
def list_declarations(status: Optional[S] = None, project_id: Optional[int] = None, paging: Paging = Depends(),
                      db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    stmt = select(Declaration)
    if user.role == Role.AGENT_AFI:
        stmt = stmt.where(or_(Declaration.assigned_to == user.id, Declaration.submitted_by == user.id))
    if status:
        stmt = stmt.where(Declaration.status == status)
    if project_id is not None:
        stmt = stmt.where(Declaration.project_id == project_id)
    return paginate(db, stmt.order_by(Declaration.id.desc()), paging, lambda d: declaration_out(db, d))


@router.get("/declarations/{decl_id}")
def get_declaration(decl_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    return declaration_detail(db, _visible(db, decl_id, user))


@router.post("/declarations/{decl_id}/complement")
def complement(decl_id: int, body: ComplementIn, db: Session = Depends(get_db),
               user: User = Depends(require_role(Role.AGENT_AFI, Role.SUPER_ADMIN))) -> dict:
    d = get_or_404(db, Declaration, decl_id, "Déclaration")
    if d.submitted_by != user.id:
        raise HTTPException(403, detail="Seul le déposant peut compléter la déclaration")
    _move(db, d, {S.NEEDS_MORE_INFORMATION}, S.SUBMITTED, user, "complement", body.description)
    d.description = f"{d.description}\n\n[Complément du {today().isoformat()}]\n{body.description}"
    d.attachments.extend(Attachment(name=a.name, ref=a.ref) for a in body.attachments)
    db.commit()
    return declaration_detail(db, d)


@router.post("/declarations/{decl_id}/start-review")
def start_review(decl_id: int, db: Session = Depends(get_db),
                 user: User = Depends(require_role(Role.AGENT_AFI))) -> dict:
    d = _assigned(db, decl_id, user)
    _move(db, d, {S.SUBMITTED}, S.UNDER_REVIEW, user, "start_review")
    db.commit()
    return declaration_detail(db, d)


@router.post("/declarations/{decl_id}/ai-analysis", status_code=201)
def ai_analysis(decl_id: int, db: Session = Depends(get_db),
                user: User = Depends(require_role(Role.AGENT_AFI))) -> dict:
    d = _assigned(db, decl_id, user)
    if d.status != S.UNDER_REVIEW:
        raise HTTPException(409, detail="L'analyse IA se fait pendant la vérification (UNDER_REVIEW)")
    if not llm_ready():
        raise HTTPException(503, detail="Analyse IA indisponible (clé non configurée)")
    m = db.get(Milestone, d.milestone_id)
    p = db.get(Project, d.project_id)
    rule = rule_out(m.rule) if m and m.rule else None
    ctx = {"project_type": p.type.value, "project_title": p.title, "milestone_title": m.title,
           "deadline": m.deadline.isoformat() if m.deadline else None, "rule": rule,
           "description": d.description, "attachments": [{"name": a.name, "ref": a.ref} for a in d.attachments]}
    try:
        findings = analysis.analyse(ctx)
    except Exception:  # never show the raw LLM error
        log.exception("AI analysis failed for declaration %s", d.id)
        raise HTTPException(503, detail="Analyse IA indisponible, réessayez plus tard") from None
    a = AiAnalysis(declaration_id=d.id, findings=findings, confidence=findings["confiance"],
                   model=get_settings().llm_model, requested_by=user.id)
    db.add(a)
    db.flush()
    audit(db, user.id, "ai.analysis", "ai_analysis", a.id,
          after={"declaration_id": d.id, "label": analysis.LABEL, "confiance": a.confidence})
    db.commit()  # status unchanged: the AI never moves a declaration
    return ai_out(a)


@router.post("/declarations/{decl_id}/report")
def report(decl_id: int, body: ReportIn, db: Session = Depends(get_db),
           user: User = Depends(require_role(Role.AGENT_AFI))) -> dict:
    d = _assigned(db, decl_id, user)
    to = {ReportVerdict.VERIFIED: S.VERIFIED, ReportVerdict.NEEDS_MORE_INFORMATION: S.NEEDS_MORE_INFORMATION,
          ReportVerdict.REJECTED: S.REJECTED}[body.verdict]
    _move(db, d, {S.UNDER_REVIEW}, to, user, "report", body.observations)
    db.add(Report(declaration_id=d.id, author_id=user.id, verdict=body.verdict, observations=body.observations,
                  missing=body.missing))
    db.commit()
    return declaration_detail(db, d)


@router.post("/declarations/{decl_id}/send")
def send(decl_id: int, db: Session = Depends(get_db), user: User = Depends(require_role(Role.AGENT_AFI))) -> dict:
    d = _assigned(db, decl_id, user)
    _move(db, d, {S.VERIFIED}, S.PENDING_SUPER_ADMIN_APPROVAL, user, "send")
    db.commit()
    return declaration_detail(db, d)


@router.post("/declarations/{decl_id}/decision")
def decide(decl_id: int, body: DecisionIn, db: Session = Depends(get_db),
           user: User = Depends(require_role(Role.SUPER_ADMIN))) -> dict:
    d = get_or_404(db, Declaration, decl_id, "Déclaration")
    if d.submitted_by == user.id:  # separation of duties
        raise HTTPException(409, detail="Vous ne pouvez pas décider sur votre propre déclaration")
    if body.decision != DecisionKind.APPROVE and len(body.comment.strip()) < 5:
        raise HTTPException(422, detail="Un motif est obligatoire pour un rejet ou une demande de complément")
    to = {DecisionKind.APPROVE: S.APPROVED, DecisionKind.REJECT: S.REJECTED,
          DecisionKind.MORE_INFO: S.NEEDS_MORE_INFORMATION}[body.decision]
    _move(db, d, {S.PENDING_SUPER_ADMIN_APPROVAL}, to, user, "decision", body.comment or None)
    db.add(Decision(declaration_id=d.id, decided_by=user.id, decision=body.decision, comment=body.comment))
    if to == S.APPROVED:  # only an approval closes the milestone and its alerts
        m = db.get(Milestone, d.milestone_id)
        m.status, m.done_at = MilestoneStatus.DONE, _now()
        audit(db, user.id, "milestone.done", "milestone", m.id, before={"status": MilestoneStatus.OPEN.value},
              after={"status": MilestoneStatus.DONE.value, "declaration_id": d.id})
        for al in db.scalars(select(Alert).where(Alert.milestone_id == m.id, Alert.status != AlertStatus.CLOSED)):
            audit(db, user.id, "alert.close", "alert", al.id, before={"status": al.status.value},
                  after={"status": AlertStatus.CLOSED.value, "reason": f"déclaration n° {d.id} approuvée"})
            al.status = AlertStatus.CLOSED
    db.commit()
    return declaration_detail(db, d)


@router.post("/declarations/{decl_id}/publish")
def publish(decl_id: int, db: Session = Depends(get_db),
            user: User = Depends(require_role(Role.SUPER_ADMIN))) -> dict:
    d = get_or_404(db, Declaration, decl_id, "Déclaration")
    _move(db, d, {S.APPROVED}, S.PUBLISHED, user, "publish")
    db.commit()
    return declaration_detail(db, d)
