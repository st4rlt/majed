"""Projects (ENTREPRENEUR / INVESTISSEUR) and their milestones.

Reading: every role. Writing: SUPER_ADMIN and ADMIN_DG. Deadlines from a rule are computed here in plain
Python (app.clock.add_days), never by the LLM. A milestone is never closed here: only an APPROVED
declaration closes it (step 3).
"""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api_utils import Paging, get_or_404, paginate, snapshot
from app.audit import audit
from app.auth import current_user, require_role
from app.clock import add_days
from app.db import get_db
from app.deadlines import compute_alerts
from app.enums import MilestoneStatus, ProjectType, Role
from app.models import DeadlineExtension, DeadlineRule, Milestone, Project, Tender, TenderLot, User
from app.serializers import milestone_out, project_detail, project_summary

router = APIRouter()
MANAGERS = (Role.SUPER_ADMIN, Role.ADMIN_DG)

PROJECT_FIELDS = ["type", "title", "status", "tender_id", "lot_id", "company", "contract_amount", "investor",
                  "file_ref", "land_ref", "commitments"]
PROJECT_STATUSES = {"EN_ATTENTE_CONTRAT", "EN_COURS", "SUSPENDU", "RECEPTION_PROVISOIRE", "CLOTURE"}
MILESTONE_FIELDS = ["title", "rule_id", "trigger_date", "deadline", "status", "responsible_id"]


class ProjectIn(BaseModel):
    type: ProjectType
    title: str = Field(min_length=3, max_length=2000)
    status: str = "EN_COURS"
    tender_id: Optional[int] = None
    lot_id: Optional[int] = None
    company: Optional[str] = Field(default=None, max_length=200)
    contract_amount: Optional[float] = Field(default=None, ge=0)
    investor: Optional[str] = Field(default=None, max_length=200)
    file_ref: Optional[str] = Field(default=None, max_length=80)
    land_ref: Optional[str] = Field(default=None, max_length=200)
    commitments: Optional[str] = Field(default=None, max_length=4000)


class ProjectPatch(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=2000)
    status: Optional[str] = None
    company: Optional[str] = Field(default=None, max_length=200)
    contract_amount: Optional[float] = Field(default=None, ge=0)
    investor: Optional[str] = Field(default=None, max_length=200)
    file_ref: Optional[str] = Field(default=None, max_length=80)
    land_ref: Optional[str] = Field(default=None, max_length=200)
    commitments: Optional[str] = Field(default=None, max_length=4000)


class MilestoneIn(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    deadline: Optional[date] = None
    rule_id: Optional[int] = None
    trigger_date: Optional[date] = None
    responsible_id: Optional[int] = None


class ExtendIn(BaseModel):
    new_deadline: date
    reason: str = Field(min_length=5, max_length=2000)
    document_ref: str = Field(min_length=3, max_length=200)  # dated document required (spec 6.1)


def _check_project(db: Session, p: Project) -> None:
    if p.status not in PROJECT_STATUSES:
        raise HTTPException(422, detail=f"status doit être l'un de {sorted(PROJECT_STATUSES)}")
    if p.type == ProjectType.ENTREPRENEUR and not p.company:
        raise HTTPException(422, detail="Un projet ENTREPRENEUR exige l'entreprise (company)")
    if p.type == ProjectType.INVESTISSEUR and not p.investor:
        raise HTTPException(422, detail="Un projet INVESTISSEUR exige l'investisseur (investor)")
    if p.tender_id is not None and db.get(Tender, p.tender_id) is None:
        raise HTTPException(422, detail="Appel d'offres introuvable")
    if p.lot_id is not None:
        lot = db.get(TenderLot, p.lot_id)
        if lot is None or (p.tender_id is not None and lot.tender_id != p.tender_id):
            raise HTTPException(422, detail="Lot introuvable pour cet appel d'offres")
        other = db.scalar(select(Project.id).where(Project.lot_id == p.lot_id))
        if other is not None and other != p.id:
            raise HTTPException(409, detail="Ce lot a déjà un projet")


def _check_user(db: Session, user_id: Optional[int]) -> None:
    if user_id is not None:
        u = db.get(User, user_id)
        if u is None or not u.active:
            raise HTTPException(422, detail="Responsable introuvable")


@router.get("/projects")
def list_projects(type: Optional[ProjectType] = None, status: Optional[str] = None, q: Optional[str] = None,
                  paging: Paging = Depends(), db: Session = Depends(get_db),
                  _: User = Depends(current_user)) -> dict:
    stmt = select(Project)
    if type:
        stmt = stmt.where(Project.type == type)
    if status:
        stmt = stmt.where(Project.status == status)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Project.title.ilike(like), Project.company.ilike(like), Project.investor.ilike(like)))
    return paginate(db, stmt.order_by(Project.id), paging, lambda p: project_summary(db, p))


@router.get("/projects/{project_id}")
def get_project(project_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)) -> dict:
    return project_detail(db, get_or_404(db, Project, project_id, "Projet"))


@router.post("/projects", status_code=201)
def create_project(body: ProjectIn, db: Session = Depends(get_db),
                   user: User = Depends(require_role(*MANAGERS))) -> dict:
    p = Project(**body.model_dump(), created_by=user.id)
    if p.lot_id is not None and p.tender_id is None:
        lot = db.get(TenderLot, p.lot_id)
        p.tender_id = lot.tender_id if lot else None
    _check_project(db, p)
    db.add(p)
    db.flush()
    audit(db, user.id, "project.create", "project", p.id, after=snapshot(p, PROJECT_FIELDS))
    db.commit()
    return project_detail(db, p)


@router.patch("/projects/{project_id}")
def update_project(project_id: int, body: ProjectPatch, db: Session = Depends(get_db),
                   user: User = Depends(require_role(*MANAGERS))) -> dict:
    p = get_or_404(db, Project, project_id, "Projet")
    values = body.model_dump(exclude_unset=True)
    before = snapshot(p, list(values))
    for k, v in values.items():
        setattr(p, k, v)
    if not p.title:
        raise HTTPException(422, detail="title ne peut pas être vide")
    _check_project(db, p)
    audit(db, user.id, "project.update", "project", p.id, before=before, after=snapshot(p, list(values)))
    db.commit()
    return project_detail(db, p)


@router.post("/projects/{project_id}/milestones", status_code=201)
def add_milestone(project_id: int, body: MilestoneIn, db: Session = Depends(get_db),
                  user: User = Depends(require_role(*MANAGERS))) -> dict:
    p = get_or_404(db, Project, project_id, "Projet")
    _check_user(db, body.responsible_id)
    deadline = body.deadline
    if body.rule_id is not None:
        rule = get_or_404(db, DeadlineRule, body.rule_id, "Règle de délai")
        if not rule.active:
            raise HTTPException(422, detail="Règle inactive : elle doit d'abord être validée par une note")
        if body.trigger_date is None:
            raise HTTPException(422, detail="trigger_date est obligatoire avec une règle")
        days = -rule.days if rule.direction == "before" else rule.days
        computed = add_days(body.trigger_date, days, rule.unit)
        if deadline is not None and deadline != computed:
            raise HTTPException(422, detail=f"L'échéance calculée par la règle est {computed.isoformat()}")
        deadline = computed
    m = Milestone(project_id=p.id, tender_id=p.tender_id, title=body.title, rule_id=body.rule_id,
                  trigger_date=body.trigger_date, deadline=deadline, responsible_id=body.responsible_id)
    db.add(m)
    db.flush()
    audit(db, user.id, "milestone.create", "milestone", m.id, after=snapshot(m, MILESTONE_FIELDS))
    db.commit()
    compute_alerts(db, user.id)
    return milestone_out(db, m)


@router.post("/milestones/{milestone_id}/extend")
def extend_milestone(milestone_id: int, body: ExtendIn, db: Session = Depends(get_db),
                     user: User = Depends(require_role(*MANAGERS))) -> dict:
    m = get_or_404(db, Milestone, milestone_id, "Jalon")
    if m.status != MilestoneStatus.OPEN:
        raise HTTPException(409, detail="Jalon déjà clôturé")
    if m.deadline is not None and body.new_deadline <= m.deadline:
        raise HTTPException(422, detail="La nouvelle échéance doit être après l'échéance actuelle")
    before = snapshot(m, ["deadline"])
    db.add(DeadlineExtension(milestone_id=m.id, old_deadline=m.deadline, new_deadline=body.new_deadline,
                             reason=body.reason, document_ref=body.document_ref, by_id=user.id))
    m.deadline = body.new_deadline
    audit(db, user.id, "milestone.extend", "milestone", m.id, before=before,
          after={"deadline": body.new_deadline.isoformat(), "reason": body.reason,
                 "document_ref": body.document_ref})
    db.commit()
    compute_alerts(db, user.id)  # alerts of the old deadline closed (kept), new ones computed
    return milestone_out(db, m)
