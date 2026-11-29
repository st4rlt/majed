"""Tenders (appels d'offres) + Excel import. Reading: every role. Writing: SUPER_ADMIN only."""
import tempfile
from datetime import date
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api_utils import Paging, get_or_404, paginate, snapshot
from app.audit import audit
from app.auth import MANAGERS, current_user, require_role
from app.config import get_settings
from app.db import get_db
from app.deadlines import compute_alerts
from app.enums import AoStage, Role, TenderNature
from app.excel_import import import_workbook
from app.models import Tender, User
from app.rules import seed_rules
from app.serializers import tender_detail, tender_summary

router = APIRouter()

TENDER_FIELDS = ["plan_no", "ref", "object", "nature", "stage", "progress_text", "market_kind", "contract_days",
                 "validity_deadline", "dg_authorization_required", "estimated_amount_ttc"]
MARKET_KINDS = {"TRAVAUX", "ETUDES", "FOURNITURES", "SERVICES"}


class TenderIn(BaseModel):
    plan_no: Optional[int] = Field(default=None, ge=1)
    ref: Optional[str] = Field(default=None, max_length=20)
    object: str = Field(min_length=3, max_length=2000)
    nature: TenderNature = TenderNature.INCONNUE
    stage: AoStage = AoStage.PLAN
    progress_text: Optional[str] = Field(default=None, max_length=4000)
    market_kind: Optional[str] = None
    contract_days: Optional[int] = Field(default=None, ge=1, le=3650)
    validity_deadline: Optional[date] = None
    dg_authorization_required: Optional[bool] = None
    estimated_amount_ttc: Optional[float] = Field(default=None, ge=0)


class TenderPatch(BaseModel):
    plan_no: Optional[int] = Field(default=None, ge=1)
    ref: Optional[str] = Field(default=None, max_length=20)
    object: Optional[str] = Field(default=None, min_length=3, max_length=2000)
    nature: Optional[TenderNature] = None
    stage: Optional[AoStage] = None
    progress_text: Optional[str] = Field(default=None, max_length=4000)
    market_kind: Optional[str] = None
    contract_days: Optional[int] = Field(default=None, ge=1, le=3650)
    validity_deadline: Optional[date] = None
    dg_authorization_required: Optional[bool] = None
    estimated_amount_ttc: Optional[float] = Field(default=None, ge=0)


def _check(db: Session, values: dict, tender_id: Optional[int] = None) -> None:
    kind = values.get("market_kind")
    if kind is not None and kind not in MARKET_KINDS:
        raise HTTPException(422, detail=f"market_kind doit être l'un de {sorted(MARKET_KINDS)}")
    for col in ("plan_no", "ref"):
        v = values.get(col)
        if v is None:
            continue
        other = db.scalar(select(Tender.id).where(getattr(Tender, col) == v))
        if other is not None and other != tender_id:
            raise HTTPException(409, detail=f"{col} « {v} » existe déjà")


@router.get("/tenders")
def list_tenders(stage: Optional[AoStage] = None, nature: Optional[TenderNature] = None, q: Optional[str] = None,
                 paging: Paging = Depends(), db: Session = Depends(get_db),
                 _: User = Depends(require_role(*MANAGERS))) -> dict:
    stmt = select(Tender)
    if stage:
        stmt = stmt.where(Tender.stage == stage)
    if nature:
        stmt = stmt.where(Tender.nature == nature)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Tender.object.ilike(like), Tender.ref.ilike(like)))
    stmt = stmt.order_by(Tender.plan_no.is_(None), Tender.plan_no, Tender.id)
    return paginate(db, stmt, paging, lambda t: tender_summary(db, t))


@router.get("/tenders/{tender_id}")
def get_tender(tender_id: int, db: Session = Depends(get_db), _: User = Depends(require_role(*MANAGERS))) -> dict:
    return tender_detail(db, get_or_404(db, Tender, tender_id, "Appel d'offres"))


@router.post("/tenders", status_code=201)
def create_tender(body: TenderIn, db: Session = Depends(get_db),
                  user: User = Depends(require_role(Role.SUPER_ADMIN))) -> dict:
    values = body.model_dump()
    _check(db, values)
    t = Tender(**values, source_file="saisie manuelle")
    db.add(t)
    db.flush()
    audit(db, user.id, "tender.create", "tender", t.id, after=snapshot(t, TENDER_FIELDS))
    db.commit()
    return tender_detail(db, t)


@router.patch("/tenders/{tender_id}")
def update_tender(tender_id: int, body: TenderPatch, db: Session = Depends(get_db),
                  user: User = Depends(require_role(Role.SUPER_ADMIN))) -> dict:
    t = get_or_404(db, Tender, tender_id, "Appel d'offres")
    values = body.model_dump(exclude_unset=True)
    if "object" in values and values["object"] is None:
        raise HTTPException(422, detail="object ne peut pas être vide")
    _check(db, values, t.id)
    before = snapshot(t, list(values))
    for k, v in values.items():
        setattr(t, k, v)
    audit(db, user.id, "tender.update", "tender", t.id, before=before, after=snapshot(t, list(values)))
    db.commit()
    return tender_detail(db, t)


@router.post("/kb/import-excel")
async def import_excel(file: UploadFile = File(...), db: Session = Depends(get_db),
                       user: User = Depends(require_role(Role.SUPER_ADMIN))) -> dict:
    name = Path(file.filename or "").name
    if not name.lower().endswith(".xlsx"):
        raise HTTPException(422, detail="Seuls les fichiers .xlsx sont acceptés")
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, detail=f"Fichier trop volumineux (max {get_settings().max_upload_mb} Mo)")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / name
        path.write_bytes(data)
        seed_rules(db)
        try:
            res = import_workbook(db, path, user.id)
        except ValueError as e:  # wrong sheet: message is ours, safe to show
            db.rollback()
            raise HTTPException(422, detail=str(e)) from e
        except Exception as e:  # corrupt file: never show the raw error
            db.rollback()
            raise HTTPException(422, detail="Fichier Excel illisible") from e
    compute_alerts(db, user.id)
    return {"run_id": res.run_id, "snapshot_date": res.snapshot_date.isoformat() if res.snapshot_date else None,
            "counts": res.counts(), "warnings": res.warnings}
