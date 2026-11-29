"""Deterministic deadline engine: tender milestones from the Excel dates, then alerts T-5 / T / T+5.

Plain Python, no LLM (spec §VI, Annexe 2). Idempotent: run it as often as you like.

Tender milestones built from the AFI sheet (only where the sheet gives the trigger date):
  EVALUATION_REF_60      sent_to_evaluation + 60 days   (art. 8 table, only for 120-day offer validity)
  EVALUATION_INTERNE_15  sent_to_evaluation + 15 working days  (INTERNE_AFI, only once activated by a DG note)
  VALIDITE_OFFRES_120    J120 read in the sheet           (CONTRACTUEL)
  RAPPEL_J120_MOINS_45   J120 - 45 days                   (INDICATIF)
Other rules (art. 72, 101-104 ...) need a trigger the sheet does not give: their milestones are added by hand.

Alerts: offsets of 5 calendar days. A milestone is late until it is DONE (for projects: an APPROVED
declaration); a submitted or verified declaration does not stop the delay. After an extension the alerts of
the old deadline are closed (kept as history) and new ones are computed on the new deadline.
"""
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import audit
from app.clock import add_days, today
from app.enums import AlertLevel, AlertStatus, AoStage, DeadlineCategory, MilestoneStatus
from app.models import Alert, DeadlineExtension, DeadlineRule, Milestone, Tender
from app.serializers import calculation

ALERT_OFFSET = 5  # calendar days
CLOSED_STAGES = {AoStage.ATTRIBUE, AoStage.CONTRAT_SIGNE, AoStage.INFRUCTUEUX}
CATEGORY_LABEL = {
    DeadlineCategory.REGLEMENTAIRE: "délai réglementaire",
    DeadlineCategory.INTERNE_AFI: "délai interne AFI (pas un délai du décret)",
    DeadlineCategory.CONTRACTUEL: "délai contractuel",
    DeadlineCategory.INDICATIF: "indicateur de gestion (non obligatoire)",
}


def _first(t: Tender, kind: str) -> Optional[datetime]:
    dates = [e.date for e in t.events if e.kind == kind and e.date]
    return min(dates) if dates else None


def _rules(db: Session) -> dict[str, DeadlineRule]:
    return {r.code: r for r in db.scalars(select(DeadlineRule))}


def _upsert(db: Session, t: Tender, rule: DeadlineRule, title: str, trigger: Optional[date], deadline: date,
            done_at: Optional[datetime]) -> int:
    """Create or refresh the tender milestone for this rule. Returns 1 if something changed."""
    m = db.scalar(select(Milestone).where(Milestone.tender_id == t.id, Milestone.project_id.is_(None),
                                          Milestone.rule_id == rule.id))
    if m is None:
        m = Milestone(tender_id=t.id, rule_id=rule.id, title=title)
        db.add(m)
    before = (m.trigger_date, m.deadline, m.status)
    extended = m.id is not None and db.scalar(
        select(DeadlineExtension.id).where(DeadlineExtension.milestone_id == m.id)) is not None
    m.trigger_date = trigger
    if not extended:  # a human extension wins over the sheet
        m.deadline = deadline
    if done_at is not None or (t.stage in CLOSED_STAGES):
        m.status, m.done_at = MilestoneStatus.DONE, done_at
    else:
        m.status, m.done_at = MilestoneStatus.OPEN, None
    return int(before != (m.trigger_date, m.deadline, m.status))


def sync_tender_milestones(db: Session) -> int:
    rules = _rules(db)
    changed = 0
    for t in db.scalars(select(Tender).where(Tender.ref.is_not(None))):
        sent = _first(t, "sent_to_evaluation")
        report = _first(t, "evaluation_report_received")
        opening = _first(t, "opening")
        if sent:
            validity_days = (t.validity_deadline - opening.date()).days if t.validity_deadline and opening else None
            r60 = rules.get("EVALUATION_REF_60")
            if r60 and r60.active and validity_days is not None and validity_days >= 100:
                changed += _upsert(db, t, r60, f"Rapport d'évaluation — AO {t.ref}", sent.date(),
                                   add_days(sent.date(), r60.days, r60.unit), report)
            r15 = rules.get("EVALUATION_INTERNE_15")
            if r15 and r15.active:
                changed += _upsert(db, t, r15, f"Rapport d'évaluation (délai interne) — AO {t.ref}", sent.date(),
                                   add_days(sent.date(), r15.days, r15.unit), report)
        if t.validity_deadline:
            award = _first(t, "ca_decision")
            rv = rules.get("VALIDITE_OFFRES_120")
            if rv and rv.active:
                changed += _upsert(db, t, rv, f"Validité des offres (J120) — AO {t.ref}", None,
                                   t.validity_deadline, award)
            rr = rules.get("RAPPEL_J120_MOINS_45")
            if rr and rr.active:
                changed += _upsert(db, t, rr, f"Rappel J120 - 45 jours — AO {t.ref}", t.validity_deadline,
                                   add_days(t.validity_deadline, -rr.days, rr.unit), award)
    db.flush()
    return changed


def is_indicative(m: Milestone) -> bool:
    return m.rule is not None and m.rule.category == DeadlineCategory.INDICATIF


def late_days(m: Milestone, now: date) -> int:
    """Days past the deadline. A reminder date (INDICATIF) is never "late"."""
    return 0 if is_indicative(m) else max(0, (now - m.deadline).days)


def alert_text(m: Milestone, level: AlertLevel, now: date) -> str:
    r = m.rule
    delta = (now - m.deadline).days
    if is_indicative(m):
        when = f"date de rappel atteinte depuis {delta} jour(s)" if delta > 0 else "date de rappel aujourd'hui"
    else:
        when = (f"{delta} jour(s) de retard" if delta > 0 else "échéance aujourd'hui" if delta == 0
                else f"{-delta} jour(s) restant(s)")
    src = (f"{r.title} — {CATEGORY_LABEL[r.category]}, {r.article or 'sans article'}"
           + (f", {r.version}" if r.version else "") + (f", note {r.note_ref}" if r.note_ref else "")) if r         else "échéance fixée manuellement"
    return (f"[{level.value}] {calculation(m)} ; date du jour {now.isoformat()} : {when}. "
            f"Source : {src}. Alertes à ±{ALERT_OFFSET} jours calendaires.")


def due_levels(deadline: date, now: date, indicative: bool = False) -> list[AlertLevel]:
    if indicative:  # a reminder date: one alert when it is reached, no escalation
        return [AlertLevel.T] if now >= deadline else []
    if now >= deadline + timedelta(days=ALERT_OFFSET):
        return [AlertLevel.T, AlertLevel.T_PLUS_5]
    if now >= deadline:
        return [AlertLevel.T]
    if now >= deadline - timedelta(days=ALERT_OFFSET):
        return [AlertLevel.T_MINUS_5]
    return []


def compute_alerts(db: Session, user_id: Optional[int] = None, now: Optional[date] = None) -> dict:
    """Create missing alerts, refresh days late, close stale ones. Returns {created, closed}."""
    now = now or today()
    sync_tender_milestones(db)
    created, closed = [], []
    for m in db.scalars(select(Milestone)):
        alerts = list(db.scalars(select(Alert).where(Alert.milestone_id == m.id)))
        live = m.status == MilestoneStatus.OPEN and m.deadline is not None and (m.rule is None or m.rule.active)
        for a in alerts:  # stale: milestone done, rule off, or deadline moved by an extension
            if a.status != AlertStatus.CLOSED and (not live or a.deadline != m.deadline):
                a.status = AlertStatus.CLOSED
                closed.append(a.id)
        if not live:
            continue
        have = {(a.level, a.deadline) for a in alerts}
        for level in due_levels(m.deadline, now, is_indicative(m)):
            if (level, m.deadline) not in have:
                a = Alert(milestone_id=m.id, level=level, deadline=m.deadline,
                          days_late=late_days(m, now), calculation=alert_text(m, level, now))
                db.add(a)
                db.flush()
                created.append(a.id)
        for a in alerts:
            if a.status != AlertStatus.CLOSED and a.deadline == m.deadline:
                a.days_late = late_days(m, now)
                a.calculation = alert_text(m, a.level, now)
    if created or closed:
        audit(db, user_id, "alerts.recompute", "alert", None,
              after={"date": now.isoformat(), "created": created, "closed": closed})
    db.commit()
    return {"created": len(created), "closed": len(closed)}
