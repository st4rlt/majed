"""Tools of the MAJED chat. Read-only: no tool approves, rejects, signs, notifies, pays or publishes.

Every fact carries a label (AnswerLabel):
  VALIDE              data validated by a human with the right role (imported AFI sheet, APPROVED declaration)
  DECLARE_NON_VALIDE  declared but not approved yet (declaration SUBMITTED ... PENDING_SUPER_ADMIN_APPROVAL)
  RECOMMANDATION_IA   AI draft (ai_analysis)
Deadlines and thresholds come from plain code (app.deadlines, app.thresholds), never from the LLM.
The user's role limits what the tools return (an AFI agent sees only their own declarations).
"""
import functools
import json
import logging
import re
import threading
from contextvars import ContextVar
from typing import Any, Optional

from langchain_core.tools import tool
from sqlalchemy import or_, select

from app import legal_search
from app.db import new_session
from app.deadlines import CATEGORY_LABEL
from app.enums import AlertStatus, AoStage, DeclarationStatus as S, MilestoneStatus, PublishStatus, Role
from app.models import (AiAnalysis, Alert, Declaration, DeadlineRule, Milestone, Project, Report, Tender, User)
from app.serializers import days_late
from app.clock import today as _today
from app.purchase import purchase_guide as _purchase
from app.thresholds import ThresholdNature, threshold_check as _threshold

NOT_FOUND = "AUCUN_RESULTAT"
DB_ERROR = "ERREUR_DONNEES"
NOT_ALLOWED = "NON_AUTORISE_POUR_CE_ROLE"
# Tender plan and portfolio figures are for the Super Admin and the DG (same rule as GET /tenders and
# /dashboard/summary): an agent follows their own work, so these tools are neither offered nor run for them.
MANAGER_TOOLS = {"portfolio_summary", "list_tenders", "tender_status"}
MAX_CHARS = 3500

# set by agent.graph.run_chat for each question: {"id", "role"}
CURRENT_USER: ContextVar[dict] = ContextVar("majed_user", default={"id": None, "role": None})

PENDING = (S.SUBMITTED, S.UNDER_REVIEW, S.NEEDS_MORE_INFORMATION, S.VERIFIED, S.PENDING_SUPER_ADMIN_APPROVAL)
STAGE_FR = {"PLAN": "au plan (non lancé)", "PUBLICATION": "publié (réception des offres)", "OUVERTURE": "ouverture",
            "EVALUATION": "en évaluation", "CONTROLE_CM": "au contrôle (commission des marchés)",
            "CONSEIL_ADMIN": "au conseil d'administration", "ATTRIBUE": "attribué",
            "CONTRAT_SIGNE": "contrat signé", "INFRUCTUEUX": "infructueux"}


def _dump(obj: Any) -> str:
    text = json.dumps(obj, ensure_ascii=False, default=str)
    return text if len(text) <= MAX_CHARS else text[:MAX_CHARS] + "…(tronqué)"


# ToolNode runs parallel tool calls in threads; SQLite (one shared connection in tests) is not safe for that.
_DB_LOCK = threading.Lock()


def _is_agent() -> bool:
    return CURRENT_USER.get().get("role") == Role.AGENT_AFI.value


def _managers_only(fn):
    @functools.wraps(fn)
    def wrapper(*a, **kw):
        return NOT_ALLOWED if _is_agent() else fn(*a, **kw)
    return wrapper


def _safe(fn):
    """Tools never raise: the agent gets a short error code instead. One tool at a time on the database."""
    @functools.wraps(fn)  # keeps the signature: LangChain builds the tool schema from it
    def wrapper(*a, **kw):
        try:
            with _DB_LOCK:
                return fn(*a, **kw)
        except Exception:
            logging.getLogger(__name__).exception("tool %s failed", fn.__name__)
            return DB_ERROR
    return wrapper


def _tender_label(t: Tender) -> str:
    return "VALIDE" if t.validation == PublishStatus.PUBLISHED else "DECLARE_NON_VALIDE"


def _decl_label(d: Declaration) -> str:
    return "VALIDE" if d.status in (S.APPROVED, S.PUBLISHED) else "DECLARE_NON_VALIDE"


def _visible_declarations(stmt):
    u = CURRENT_USER.get()
    if u.get("role") == Role.AGENT_AFI.value:
        stmt = stmt.where(or_(Declaration.assigned_to == u["id"], Declaration.submitted_by == u["id"]))
    return stmt


def _alert_line(db, a: Alert) -> dict:
    m = db.get(Milestone, a.milestone_id)
    t = db.get(Tender, m.tender_id) if m.tender_id else None
    p = db.get(Project, m.project_id) if m.project_id else None
    r = m.rule
    return {"label": "VALIDE",  # computed by code from validated data (sheet, milestones), not declared
            "niveau": a.level.value, "jalon": m.title, "ao": t.ref if t else None,
            "projet": {"id": p.id, "titre": p.title[:80]} if p else None, "echeance": a.deadline.isoformat(),
            "jours_de_retard": a.days_late,
            "categorie": CATEGORY_LABEL[r.category] if r else "échéance saisie manuellement",
            "code_categorie": r.category.value if r else None,
            "article": r.article if r else None, "calcul": a.calculation[:300]}


# ---------- tools ----------


@tool
@_safe
@_managers_only
def portfolio_summary() -> str:
    """Overview numbers: tenders per stage, projects per type, late milestones, pending declarations and approvals,
    open alerts per level, date of the imported AFI sheet."""
    from app.routes_alerts import dashboard
    with new_session() as db:
        out = dashboard(db, None)
    out["label"] = "VALIDE"
    out["source"] = "tableau de suivi AFI importé + données MAJED"
    return _dump(out)


@tool
@_safe
@_managers_only
def list_tenders(stage: Optional[str] = None, query: Optional[str] = None) -> str:
    """List tenders (appels d'offres). stage: PLAN, PUBLICATION, OUVERTURE, EVALUATION, CONTROLE_CM, CONSEIL_ADMIN,
    ATTRIBUE, CONTRAT_SIGNE, INFRUCTUEUX. query: words of the object or a reference like 11/2026."""
    with new_session() as db:
        stmt = select(Tender).where(Tender.ref.is_not(None))
        if stage:
            try:
                stmt = stmt.where(Tender.stage == AoStage(stage.upper()))
            except ValueError:
                return f"{NOT_FOUND}: étape inconnue {stage}"
        if query:
            stmt = stmt.where(or_(Tender.object.ilike(f"%{query}%"), Tender.ref.ilike(f"%{query}%")))
        rows = db.scalars(stmt.order_by(Tender.plan_no).limit(25)).all()
        if not rows:
            return NOT_FOUND
        return _dump([{"ao": t.ref, "objet": t.object[:90], "etape": STAGE_FR[t.stage.value],
                       "validite_offres_J120": t.validity_deadline, "label": _tender_label(t)} for t in rows])


@tool
@_safe
@_managers_only
def tender_status(ref: str) -> str:
    """Status of ONE tender by its reference ("11/2026", "AO 14/2026"): stage, lots and winners, dated steps from the
    AFI sheet (with source cell), open deadlines and alerts."""
    m = re.search(r"(\d{1,2})\s*/\s*(\d{4})", ref)
    if not m:
        return f"{NOT_FOUND}: référence attendue sous la forme 11/2026"
    key = f"{int(m.group(1)):02d}/{m.group(2)}"
    with new_session() as db:
        t = db.scalar(select(Tender).where(Tender.ref == key))
        if t is None:
            return f"{NOT_FOUND}: AO {key} absent du tableau"
        ms = db.scalars(select(Milestone).where(Milestone.tender_id == t.id)).all()
        alerts = db.scalars(select(Alert).where(Alert.milestone_id.in_([x.id for x in ms] or [-1]),
                                                Alert.status == AlertStatus.OPEN)).all()
        return _dump({
            "ao": t.ref, "objet": t.object[:200], "etape": STAGE_FR[t.stage.value], "label": _tender_label(t),
            "source": f"tableau de suivi AFI, ligne {t.source_row}",
            "lots": [{"lot": lot.lot_no, "attributaire": lot.winner, "montant_dt": lot.amount_dt,
                      "statut": lot.status} for lot in t.lots],
            "etapes_datees": [{"etape": e.kind, "date": e.date.date().isoformat() if e.date else None,
                               "cellule": e.source_cell} for e in t.events if e.date][:12],
            "validite_offres_J120": t.validity_deadline,
            "jalons_ouverts": [{"jalon": x.title, "echeance": x.deadline, "jours_de_retard": days_late(x),
                                "categorie": CATEGORY_LABEL[x.rule.category] if x.rule else None}
                               for x in ms if x.status == MilestoneStatus.OPEN],
            "alertes_ouvertes": [_alert_line(db, a) for a in alerts][:8]})


@tool
@_safe
def late_items(category: Optional[str] = None) -> str:
    """Open alerts (late or soon due), most late first. category: REGLEMENTAIRE, INTERNE_AFI, CONTRACTUEL, INDICATIF.
    Each item says the deadline category (legal / internal / contractual / indicator) and how it was computed."""
    with new_session() as db:
        stmt = select(Alert).where(Alert.status == AlertStatus.OPEN).order_by(Alert.days_late.desc())
        if _is_agent():  # same as GET /alerts: an agent sees project alerts, not the tender plan
            stmt = stmt.join(Milestone, Milestone.id == Alert.milestone_id).where(Milestone.tender_id.is_(None))
        rows = [_alert_line(db, a) for a in db.scalars(stmt.limit(60))]
        if category:
            rows = [r for r in rows if r["code_categorie"] == category.strip().upper()]
        return _dump({"total": len(rows), "alertes": rows[:20]})  # an empty list is an answer, not a miss


@tool
@_safe
def project_status(query: str) -> str:
    """One project or a few: by id ("12"), company, investor or words of the title. Milestones with deadlines,
    status and days late, declarations in progress."""
    with new_session() as db:
        if query.strip().isdigit():
            ps = [p for p in [db.get(Project, int(query))] if p]
        else:
            like = f"%{query.strip()}%"
            ps = db.scalars(select(Project).where(or_(Project.title.ilike(like), Project.company.ilike(like),
                                                      Project.investor.ilike(like))).limit(5)).all()
        if not ps:
            return NOT_FOUND
        out = []
        for p in ps:
            decls = db.scalars(_visible_declarations(select(Declaration).where(Declaration.project_id == p.id))).all()
            out.append({"id": p.id, "type": p.type.value, "titre": p.title[:120], "entreprise": p.company,
                        "investisseur": p.investor, "statut": p.status,
                        "jalons": [{"jalon": m.title, "echeance": m.deadline, "statut": m.status.value,
                                    "jours_de_retard": days_late(m),
                                    "label": "VALIDE" if m.status == MilestoneStatus.DONE else None}
                                   for m in p.milestones],
                        "declarations": [{"id": d.id, "statut": d.status.value, "label": _decl_label(d)}
                                         for d in decls]})
        return _dump(out)


@tool
@_safe
def pending_declarations(only_waiting_approval: bool = False) -> str:
    """Declarations not yet approved (submitted, under review, need more info, verified, waiting for the Super
    Admin). only_waiting_approval=True: only those waiting for the Super Admin decision."""
    with new_session() as db:
        statuses = (S.PENDING_SUPER_ADMIN_APPROVAL,) if only_waiting_approval else PENDING
        stmt = _visible_declarations(select(Declaration).where(Declaration.status.in_(statuses)))
        rows = db.scalars(stmt.order_by(Declaration.submitted_at)).all()
        if not rows:
            return _dump({"total": 0, "declarations": []})  # "none pending" is a real answer
        out = []
        for d in rows[:20]:
            m, p = db.get(Milestone, d.milestone_id), db.get(Project, d.project_id)
            agent = db.get(User, d.assigned_to) if d.assigned_to else None
            out.append({"id": d.id, "statut": d.status.value, "label": "DECLARE_NON_VALIDE", "projet": p.title[:80],
                        "jalon": m.title, "echeance_jalon": m.deadline, "deposee_le": d.submitted_at.date(),
                        "agent": agent.name if agent else None})
        return _dump(out)


@tool
@_safe
def declaration_details(declaration_id: int) -> str:
    """One declaration: status, attachments, agent report (verdict, missing documents) and the AI draft
    (labelled RECOMMANDATION_IA)."""
    with new_session() as db:
        d = db.scalar(_visible_declarations(select(Declaration).where(Declaration.id == declaration_id)))
        if d is None:
            return NOT_FOUND
        rep = db.scalar(select(Report).where(Report.declaration_id == d.id).order_by(Report.id.desc()))
        ai = db.scalar(select(AiAnalysis).where(AiAnalysis.declaration_id == d.id).order_by(AiAnalysis.id.desc()))
        return _dump({
            "id": d.id, "statut": d.status.value, "label": _decl_label(d), "description": d.description[:600],
            "pieces_jointes": [a.name for a in d.attachments],
            "rapport_agent": {"verdict": rep.verdict.value, "observations": rep.observations[:400],
                              "pieces_manquantes": rep.missing} if rep else None,
            "analyse_ia": {"label": "RECOMMANDATION_IA", "constat": ai.findings.get("constat"),
                           "elements_manquants": ai.findings.get("elements_manquants"),
                           "confiance": ai.confidence} if ai else None})


@tool
@_safe
def threshold_check(nature: str, amount_ttc: float) -> str:
    """Art. 50 simplified-procedure check (plain code). nature: TRAVAUX, ETUDES_INFO (studies in IT / telecom),
    FOURNITURES_INFO (IT goods or services), FOURNITURES (goods or services, other sectors), ETUDES (other studies).
    amount_ttc: estimated amount, all taxes included, in dinars."""
    try:
        n = ThresholdNature(nature.upper())
    except ValueError:
        return f"{NOT_FOUND}: nature inconnue {nature}"
    return _dump(_threshold(n, float(amount_ttc)))


@tool
@_safe
def purchase_guide(need: str, quantity: Optional[float] = None, unit_price_ttc: Optional[float] = None,
                   total_ttc: Optional[float] = None, nature: Optional[str] = None) -> str:
    """Guide for a purchase need ("je veux acheter 50 PC", "nheb nechri 10 imprimantes", "اقتناء حواسيب"):
    nature, estimated TTC total (computed by code), procedure (consultation art. 5 / simplified art. 50-51 /
    appel d'offres art. 41-53), commission, steps, fractionnement risk (art. 9), AFI plan lines of the same nature.
    need: the user's wording. Pass ONLY amounts the user gave (dinars TTC): total_ttc, or quantity +
    unit_price_ttc. Never estimate a price. nature (optional, only if the user said it): TRAVAUX, ETUDES_INFO,
    FOURNITURES_INFO, FOURNITURES, ETUDES. If the result lists "informations_manquantes", ask the user for them."""
    with new_session() as db:
        return _dump(_purchase(db, need, quantity=quantity, unit_price_ttc=unit_price_ttc, total_ttc=total_ttc,
                               nature=(nature or "").upper() or None, year=_today().year,
                               with_plan=not _is_agent()))


@tool
@_safe
def search_legal(question_in_french: str, original_question: str = "") -> str:
    """Search the published legal base: decree 2014-1039 (articles), ONMP / HAICOP guides (by page), AFI framing
    document. Give the question in French; also pass the user's original wording if it was in Arabic.
    Each passage has its citation (text, article or page, version) and its rank (REGLEMENTAIRE, DOCTRINE_ONMP,
    INTERNE_AFI)."""
    hits = legal_search.search_legal(question_in_french, k=4)
    if original_question and original_question != question_in_french:
        seen = {(h["doc_id"], h["page"]) for h in hits}
        hits += [h for h in legal_search.search_legal(original_question, k=3) if (h["doc_id"], h["page"]) not in seen]
    if not hits:
        return NOT_FOUND
    return _dump([{"citation": h["citation"], "rang": h["rank"], "statut": h["status"], "texte": h["text"][:700]}
                  for h in hits[:5]])


@tool
@_safe
def get_decree_article(number: int) -> str:
    """Full text of one article of decree 2014-1039 (original version), with its citation."""
    with new_session() as db:
        hit = legal_search.get_article(db, int(number))
    if hit is None:
        return f"{NOT_FOUND}: article {number} non publié dans la base"
    return _dump({"citation": hit["citation"], "rang": hit["rank"], "statut": hit["status"],
                  "texte": hit["text"][:2500]})


@tool
@_safe
def deadline_rules() -> str:
    """Catalogue of deadline rules: days, unit (calendar / working), trigger, category (legal / internal /
    contractual / indicator), article and version, active or not (internal rules need a validated DG note).
    Call it FIRST for any question about a delay ("15 jours", "is this delay legal", "how many days")."""
    with new_session() as db:
        rules = db.scalars(select(DeadlineRule).order_by(DeadlineRule.id)).all()
        return _dump([{"code": r.code, "titre": r.title[:90], "jours": r.days,
                       "unite": "ouvrables" if r.unit.value == "WORKING" else "calendaires",
                       "sens": r.direction, "declencheur": r.trigger[:80], "categorie": CATEGORY_LABEL[r.category],
                       "article": r.article, "actif": r.active, "note_dg": r.note_ref} for r in rules])


TOOLS = [portfolio_summary, list_tenders, tender_status, late_items, project_status, pending_declarations,
         declaration_details, threshold_check, purchase_guide, search_legal, get_decree_article, deadline_rules]
LEGAL_TOOLS = {"search_legal", "get_decree_article"}


def tools_for(role: Optional[str]) -> list:
    """Tools offered to the model for this role (the tools also check the role when they run)."""
    return [t for t in TOOLS if not (role == Role.AGENT_AFI.value and t.name in MANAGER_TOOLS)]
