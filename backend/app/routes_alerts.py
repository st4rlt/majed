"""Alerts, art. 50 threshold check, dashboard summary."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api_utils import Paging, get_or_404, iso, paginate
from app.audit import audit
from app.auth import MANAGERS, current_user, require_role
from app.db import get_db
from app.deadlines import CATEGORY_LABEL, compute_alerts
from app.enums import (AlertLevel, AlertStatus, AoStage, DeadlineCategory, DeclarationStatus, MilestoneStatus,
                       ProjectType, Role)
from app.models import Alert, DeadlineRule, Declaration, ImportRun, Milestone, Project, Tender, User
from app.serializers import days_late, user_ref
from app.thresholds import ThresholdNature, threshold_check

router = APIRouter()


def alert_out(db: Session, a: Alert) -> dict:
    m = db.get(Milestone, a.milestone_id)
    p = db.get(Project, m.project_id) if m.project_id else None
    t = db.get(Tender, m.tender_id) if m.tender_id else None
    r = m.rule
    return {"id": a.id, "level": a.level.value, "status": a.status.value,
            "project": {"id": p.id, "title": p.title} if p else None,
            "tender": {"id": t.id, "ref": t.ref} if t else None,
            "milestone": {"id": m.id, "title": m.title, "status": m.status.value},
            "responsible": user_ref(db, m.responsible_id), "deadline": iso(a.deadline),
            "created_at": iso(a.created_at), "days_late": a.days_late,
            "rule": {"code": r.code, "title": r.title, "category": r.category.value,
                     "category_label": CATEGORY_LABEL[r.category], "article": r.article, "version": r.version}
            if r else None,
            "calculation": a.calculation}


@router.get("/alerts")
def list_alerts(level: Optional[AlertLevel] = None, status: Optional[AlertStatus] = None,
                project_id: Optional[int] = None, tender_id: Optional[int] = None,
                category: Optional[DeadlineCategory] = None, paging: Paging = Depends(),
                db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    stmt = select(Alert).join(Milestone, Milestone.id == Alert.milestone_id)
    if user.role == Role.AGENT_AFI:  # an agent follows projects, not the tender plan
        stmt = stmt.where(Milestone.tender_id.is_(None))
    if level:
        stmt = stmt.where(Alert.level == level)
    if status:
        stmt = stmt.where(Alert.status == status)
    if project_id is not None:
        stmt = stmt.where(Milestone.project_id == project_id)
    if tender_id is not None:
        stmt = stmt.where(Milestone.tender_id == tender_id)
    if category:
        stmt = stmt.join(DeadlineRule, DeadlineRule.id == Milestone.rule_id).where(DeadlineRule.category == category)
    stmt = stmt.order_by(Alert.days_late.desc(), Alert.deadline, Alert.id)
    return paginate(db, stmt, paging, lambda a: alert_out(db, a))


@router.post("/alerts/recompute")
def recompute(db: Session = Depends(get_db), user: User = Depends(require_role(*MANAGERS))) -> dict:
    return compute_alerts(db, user.id)


class AlertPatch(BaseModel):
    status: AlertStatus
    comment: Optional[str] = Field(default=None, max_length=1000)


@router.patch("/alerts/{alert_id}")
def update_alert(alert_id: int, body: AlertPatch, db: Session = Depends(get_db),
                 user: User = Depends(require_role(*MANAGERS))) -> dict:
    a = get_or_404(db, Alert, alert_id, "Alerte")
    m = db.get(Milestone, a.milestone_id)
    if body.status == AlertStatus.CLOSED and m.status == MilestoneStatus.OPEN and a.deadline == m.deadline:
        # closing by hand would hide a live delay: approve the declaration or extend the deadline instead
        raise HTTPException(409, detail="Jalon toujours ouvert : l'alerte se ferme par approbation ou prorogation")
    before = {"status": a.status.value}
    a.status = body.status
    audit(db, user.id, "alert.update", "alert", a.id, before=before,
          after={"status": a.status.value, "comment": body.comment})
    db.commit()
    return alert_out(db, a)


class ThresholdIn(BaseModel):
    nature: ThresholdNature
    amount_ttc: float = Field(gt=0, le=1e12)


@router.post("/tools/threshold-check")
def threshold(body: ThresholdIn, _: User = Depends(current_user)) -> dict:
    return threshold_check(body.nature, body.amount_ttc)


@router.get("/dashboard/summary")
def dashboard(db: Session = Depends(get_db), _: User = Depends(require_role(*MANAGERS))) -> dict:
    stages = dict(db.execute(select(Tender.stage, func.count()).where(Tender.ref.is_not(None))
                             .group_by(Tender.stage)).all())
    types = dict(db.execute(select(Project.type, func.count()).group_by(Project.type)).all())
    levels = dict(db.execute(select(Alert.level, func.count()).where(Alert.status == AlertStatus.OPEN)
                             .group_by(Alert.level)).all())
    decl = dict(db.execute(select(Declaration.status, func.count()).group_by(Declaration.status)).all())
    open_ms = db.scalars(select(Milestone).where(Milestone.status == MilestoneStatus.OPEN)).all()
    last = db.scalar(select(ImportRun).order_by(ImportRun.id.desc()))
    pending = (DeclarationStatus.SUBMITTED, DeclarationStatus.UNDER_REVIEW, DeclarationStatus.NEEDS_MORE_INFORMATION,
               DeclarationStatus.VERIFIED)
    return {"tenders_by_stage": {s.value: stages.get(s, 0) for s in AoStage},
            "tenders_in_plan_not_launched": db.scalar(select(func.count()).select_from(Tender)
                                                      .where(Tender.ref.is_(None))) or 0,
            "projects_by_type": {t.value: types.get(t, 0) for t in ProjectType},
            "late_milestones": sum(1 for m in open_ms if days_late(m) > 0),
            "pending_declarations": sum(decl.get(s, 0) for s in pending),
            "pending_approvals": decl.get(DeclarationStatus.PENDING_SUPER_ADMIN_APPROVAL, 0),
            "alerts": {lv.value: levels.get(lv, 0) for lv in AlertLevel},
            "data_as_of": iso(last.snapshot_date) if last else None,
            "updated_at": iso(last.created_at) if last else None}
