"""Deadline rules, legal sources (KB), users list, audit log."""
from datetime import date
from typing import Optional

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api_utils import Paging, get_or_404, paginate, snapshot
from app.audit import audit
from app.auth import MANAGERS, current_user, require_role
from app.db import get_db, new_session
from app.deadlines import compute_alerts
from app.enums import DeadlineCategory, PublishStatus, Role, SourceRank, SourceStatus
from app import legal_search
from app.models import AuditLog, DeadlineRule, LegalDoc, User
from app.serializers import audit_out, legal_doc_out, rule_out, user_out

log = logging.getLogger(__name__)
router = APIRouter()

DOC_FIELDS = ["title", "ref", "article", "rank", "status", "version", "effective_date", "url", "file",
              "replaces_id", "publish_status", "validated_by"]


# ---------- deadline rules ----------


class ActivateIn(BaseModel):
    note_ref: str = Field(min_length=3, max_length=200)  # DG note that makes the internal delay binding
    note_date: date


@router.get("/deadline-rules")
def list_rules(db: Session = Depends(get_db), _: User = Depends(require_role(*MANAGERS))) -> list[dict]:
    return [rule_out(r) for r in db.scalars(select(DeadlineRule).order_by(DeadlineRule.id))]


@router.post("/deadline-rules/{rule_id}/activate")
def activate_rule(rule_id: int, body: ActivateIn, db: Session = Depends(get_db),
                  user: User = Depends(require_role(Role.SUPER_ADMIN))) -> dict:
    r = get_or_404(db, DeadlineRule, rule_id, "Règle de délai")
    if r.category != DeadlineCategory.INTERNE_AFI:
        raise HTTPException(422, detail="Seules les règles INTERNE_AFI s'activent par une note")
    fields = ["active", "note_ref", "note_date", "validated_by"]
    before = snapshot(r, fields)
    r.active, r.note_ref, r.note_date, r.validated_by = True, body.note_ref, body.note_date, user.id
    audit(db, user.id, "rule.activate", "deadline_rule", r.id, before=before, after=snapshot(r, fields))
    db.commit()
    compute_alerts(db, user.id)  # the rule now produces milestones and alerts
    return rule_out(r)


# ---------- legal sources ----------


class LegalDocIn(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    ref: str = Field(min_length=2, max_length=120)
    article: Optional[str] = Field(default=None, max_length=40)
    rank: SourceRank
    status: SourceStatus = SourceStatus.NON_CONFIRME
    version: str = Field(min_length=2, max_length=120)
    effective_date: Optional[date] = None
    url: Optional[str] = Field(default=None, max_length=500)
    text: Optional[str] = Field(default=None, max_length=200_000)
    replaces_id: Optional[int] = None


@router.get("/kb/sources")
def list_sources(rank: Optional[SourceRank] = None, status: Optional[SourceStatus] = None,
                 publish_status: Optional[PublishStatus] = None, paging: Paging = Depends(),
                 db: Session = Depends(get_db), _: User = Depends(require_role(Role.SUPER_ADMIN))) -> dict:
    stmt = select(LegalDoc)
    if rank:
        stmt = stmt.where(LegalDoc.rank == rank)
    if status:
        stmt = stmt.where(LegalDoc.status == status)
    if publish_status:
        stmt = stmt.where(LegalDoc.publish_status == publish_status)
    return paginate(db, stmt.order_by(LegalDoc.id), paging, legal_doc_out)


@router.get("/kb/sources/{doc_id}")
def get_source(doc_id: int, db: Session = Depends(get_db), _: User = Depends(require_role(Role.SUPER_ADMIN))) -> dict:
    return legal_doc_out(get_or_404(db, LegalDoc, doc_id, "Source"), with_text=True)


@router.post("/kb/sources", status_code=201)
def create_source(body: LegalDocIn, db: Session = Depends(get_db),
                  user: User = Depends(require_role(Role.SUPER_ADMIN))) -> dict:
    if body.replaces_id is not None:
        get_or_404(db, LegalDoc, body.replaces_id, "Source remplacée")
    d = LegalDoc(**body.model_dump(), publish_status=PublishStatus.DRAFT)
    db.add(d)
    db.flush()
    audit(db, user.id, "kb.create", "legal_doc", d.id, after=snapshot(d, DOC_FIELDS))
    db.commit()
    return legal_doc_out(d)


def reindex_now() -> None:
    try:
        with new_session() as db:
            log.info("legal index rebuilt: %d passages", legal_search.build_index(db))
    except Exception:
        log.exception("legal index rebuild failed")


@router.post("/kb/sources/{doc_id}/publish")
def publish_source(doc_id: int, background: BackgroundTasks, db: Session = Depends(get_db),
                   user: User = Depends(require_role(Role.SUPER_ADMIN))) -> dict:
    d = get_or_404(db, LegalDoc, doc_id, "Source")
    if d.publish_status == PublishStatus.PUBLISHED:
        raise HTTPException(409, detail="Source déjà publiée")
    before = snapshot(d, ["publish_status", "validated_by"])
    d.publish_status, d.validated_by = PublishStatus.PUBLISHED, user.id
    if d.replaces_id is not None:  # the older version stays for history, marked as replaced
        old = db.get(LegalDoc, d.replaces_id)
        if old is not None and old.status != SourceStatus.ABROGE:
            audit(db, user.id, "kb.replace", "legal_doc", old.id, before={"status": old.status.value},
                  after={"status": SourceStatus.MODIFIE.value, "replaced_by": d.id})
            old.status = SourceStatus.MODIFIE
    audit(db, user.id, "kb.publish", "legal_doc", d.id, before=before,
          after=snapshot(d, ["publish_status", "validated_by"]))
    db.commit()
    background.add_task(reindex_now)  # a published source becomes searchable; a draft never is
    return legal_doc_out(d)


@router.post("/kb/reindex", status_code=202)
def reindex(background: BackgroundTasks, _: User = Depends(require_role(Role.SUPER_ADMIN))) -> dict:
    background.add_task(reindex_now)
    return {"status": "started"}


@router.get("/kb/search")
def kb_search(q: str = Query(min_length=2, max_length=500), k: int = Query(5, ge=1, le=20),
              _: User = Depends(require_role(Role.SUPER_ADMIN))) -> dict:
    return {"items": legal_search.search_legal(q, k)}


@router.get("/kb/articles/{number}")
def kb_article(number: int, db: Session = Depends(get_db), _: User = Depends(require_role(Role.SUPER_ADMIN))) -> dict:
    hit = legal_search.get_article(db, number)
    if hit is None:
        raise HTTPException(404, detail=f"Article {number} non publié dans la base juridique")
    return hit


# ---------- users + audit ----------


@router.get("/users")
def list_users(role: Optional[Role] = None, db: Session = Depends(get_db),
               _: User = Depends(require_role(Role.SUPER_ADMIN, Role.ADMIN_DG))) -> list[dict]:
    stmt = select(User).where(User.active.is_(True))
    if role:
        stmt = stmt.where(User.role == role)
    return [user_out(u) for u in db.scalars(stmt.order_by(User.name))]


@router.get("/audit")
def list_audit(entity_type: Optional[str] = None, entity_id: Optional[int] = None, action: Optional[str] = None,
               paging: Paging = Depends(), db: Session = Depends(get_db),
               _: User = Depends(require_role(Role.SUPER_ADMIN))) -> dict:
    stmt = select(AuditLog)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    return paginate(db, stmt.order_by(AuditLog.id.desc()), paging, lambda a: audit_out(db, a))
