"""Model -> JSON shapes of docs/MAJED_contract.md ("Shapes")."""
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api_utils import iso
from app.clock import HOLIDAYS_NOTE, today
from app.enums import AlertStatus, DayUnit, MilestoneStatus
from app.models import (Alert, AuditLog, DeadlineExtension, DeadlineRule, LegalDoc, Milestone, Project, Tender,
                        TenderEvent, TenderLot, User)


def user_ref(db: Session, user_id: Optional[int]) -> Optional[dict]:
    if user_id is None:
        return None
    u = db.get(User, user_id)
    return {"id": u.id, "name": u.name} if u else None


def user_out(u: User) -> dict:
    return {"id": u.id, "name": u.name, "email": u.email, "role": u.role.value, "active": u.active}


# ---------- rules + milestones ----------


def rule_out(r: Optional[DeadlineRule]) -> Optional[dict]:
    if r is None:
        return None
    return {"id": r.id, "code": r.code, "title": r.title, "category": r.category.value, "article": r.article,
            "version": r.version, "trigger": r.trigger, "days": r.days, "unit": r.unit.value,
            "direction": r.direction, "applies_to": r.applies_to, "active": r.active, "note_ref": r.note_ref,
            "note_date": iso(r.note_date), "comment": r.comment}


def days_late(m: Milestone) -> int:
    if m.status != MilestoneStatus.OPEN or m.deadline is None:
        return 0
    return max(0, (today() - m.deadline).days)


def calculation(m: Milestone) -> Optional[str]:
    """Readable detail of how the deadline was obtained, so users can check it (spec 6.1)."""
    r = m.rule
    if r is None or m.trigger_date is None:
        return "Échéance saisie manuellement" if m.deadline else None
    sign = "-" if r.direction == "before" else "+"
    unit = "jours ouvrables" if r.unit == DayUnit.WORKING else "jours calendaires"
    extra = f" ({HOLIDAYS_NOTE})" if r.unit == DayUnit.WORKING else ""
    src = f"{r.article}" if r.article else r.category.value
    return f"{m.trigger_date.isoformat()} {sign} {r.days} {unit}{extra} = {iso(m.deadline)} — {src}"


def milestone_out(db: Session, m: Milestone) -> dict:
    ext = db.scalars(select(DeadlineExtension).where(DeadlineExtension.milestone_id == m.id)
                     .order_by(DeadlineExtension.id)).all()
    return {"id": m.id, "project_id": m.project_id, "tender_id": m.tender_id, "title": m.title,
            "deadline": iso(m.deadline), "trigger_date": iso(m.trigger_date), "status": m.status.value,
            "days_late": days_late(m), "rule": rule_out(m.rule), "calculation": calculation(m),
            "responsible": user_ref(db, m.responsible_id), "done_at": iso(m.done_at),
            "extensions": [{"id": e.id, "old_deadline": iso(e.old_deadline), "new_deadline": iso(e.new_deadline),
                            "reason": e.reason, "document_ref": e.document_ref, "by": user_ref(db, e.by_id),
                            "at": iso(e.created_at)} for e in ext]}


def _open_alerts(db: Session, milestone_ids: list[int]) -> int:
    if not milestone_ids:
        return 0
    return db.scalar(select(func.count()).select_from(Alert).where(
        Alert.milestone_id.in_(milestone_ids), Alert.status == AlertStatus.OPEN)) or 0


# ---------- tenders ----------


def _tender_milestones(db: Session, t: Tender) -> list[Milestone]:
    return list(db.scalars(select(Milestone).where(Milestone.tender_id == t.id).order_by(Milestone.deadline)))


def tender_summary(db: Session, t: Tender) -> dict:
    ms = _tender_milestones(db, t)
    upcoming = [m.deadline for m in ms if m.status == MilestoneStatus.OPEN and m.deadline]
    return {"id": t.id, "plan_no": t.plan_no, "ref": t.ref, "object": t.object, "nature": t.nature.value,
            "market_kind": t.market_kind, "stage": t.stage.value, "contract_days": t.contract_days,
            "validity_deadline": iso(t.validity_deadline), "next_deadline": iso(min(upcoming)) if upcoming else None,
            "open_alerts": _open_alerts(db, [m.id for m in ms]),
            "lots": len(t.lots), "awarded_lots": sum(1 for lot in t.lots if lot.winner)}


def lot_out(db: Session, lot: TenderLot) -> dict:
    pid = db.scalar(select(Project.id).where(Project.lot_id == lot.id))
    return {"id": lot.id, "tender_id": lot.tender_id, "lot_no": lot.lot_no, "label": lot.label,
            "winner": lot.winner, "amount_dt": lot.amount_dt, "status": lot.status, "cm_number": lot.cm_number,
            "cm_observation": lot.cm_observation, "ca_number": lot.ca_number, "ca_observation": lot.ca_observation,
            "project_id": pid}


def event_out(e: TenderEvent) -> dict:
    return {"id": e.id, "lot_id": e.lot_id, "phase": e.phase.value, "kind": e.kind, "date": iso(e.date),
            "raw_value": e.raw_value, "source_cell": e.source_cell}


def tender_detail(db: Session, t: Tender) -> dict:
    return {**tender_summary(db, t), "progress_text": t.progress_text,
            "dg_authorization_required": t.dg_authorization_required,
            "estimated_amount_ttc": t.estimated_amount_ttc, "validation": t.validation.value,
            "lots": [lot_out(db, lot) for lot in t.lots],
            "lot_count": len(t.lots),
            "events": [event_out(e) for e in sorted(t.events, key=lambda e: (e.date is None, e.date))],
            "milestones": [milestone_out(db, m) for m in _tender_milestones(db, t)],
            "source": {"file": t.source_file, "row": t.source_row, "import_run_id": t.import_run_id}}


# ---------- projects ----------


def project_summary(db: Session, p: Project) -> dict:
    ms = p.milestones
    done = sum(1 for m in ms if m.status == MilestoneStatus.DONE)
    return {"id": p.id, "type": p.type.value, "title": p.title, "company": p.company, "investor": p.investor,
            "status": p.status, "progress_pct": round(100 * done / len(ms)) if ms else 0,
            "milestones": len(ms), "late_milestones": sum(1 for m in ms if days_late(m) > 0),
            "open_alerts": _open_alerts(db, [m.id for m in ms]), "tender_id": p.tender_id}


def project_detail(db: Session, p: Project) -> dict:
    tender = db.get(Tender, p.tender_id) if p.tender_id else None
    lot = db.get(TenderLot, p.lot_id) if p.lot_id else None
    return {**project_summary(db, p), "lot_id": p.lot_id, "lot_no": lot.lot_no if lot else None,
            "tender_ref": tender.ref if tender else None, "contract_amount": p.contract_amount,
            "file_ref": p.file_ref, "land_ref": p.land_ref, "commitments": p.commitments,
            "created_by": user_ref(db, p.created_by), "created_at": iso(p.created_at),
            "milestones": [milestone_out(db, m) for m in p.milestones]}


# ---------- knowledge + audit ----------


def legal_doc_out(d: LegalDoc, with_text: bool = False) -> dict[str, Any]:
    out = {"id": d.id, "title": d.title, "ref": d.ref, "article": d.article, "rank": d.rank.value,
           "status": d.status.value, "version": d.version, "effective_date": iso(d.effective_date), "url": d.url,
           "file": d.file, "replaces_id": d.replaces_id, "publish_status": d.publish_status.value,
           "validated_by": d.validated_by, "created_at": iso(d.created_at)}
    if with_text:
        out["text"] = d.text
    return out


def audit_out(db: Session, a: AuditLog) -> dict:
    return {"id": a.id, "user": user_ref(db, a.user_id), "action": a.action, "entity_type": a.entity_type,
            "entity_id": a.entity_id, "before_after": a.before_after, "created_at": iso(a.created_at)}
