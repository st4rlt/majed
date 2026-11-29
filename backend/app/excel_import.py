"""Import AFI's tender tracking Excel (sheet "آجال الصفقات") into tender / tender_lot / tender_event / project.

Rules (CLAUDE.md): no guessing. Every value keeps its source cell. A cell that cannot be read (formula
leftovers like 1900-01-01, "#NUM!", "/") is stored as None and listed in the import warnings.
Re-importing the same file updates rows in place (key: the plan number N°).

Columns (header row = the one whose column B is "N°"):
  B N° · C Référence (and lot label) · D Objet · F Nature · G délais contractuels (jours) · H/I/J/K progression
  L insertion plan · N insertion TUNEPS · O ouverture · Q envoi évaluation · S réception rapport
  U autorisation DG · Y J120 validité · AA n° CM · AB soumission CM · AC observation CM · AD titulaire
  AE n° CA · AF date CA · AG observation CA · AH signature PDG · AI enregistrement recette · AJ montant
"""
import hashlib
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

import openpyxl
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import audit
from app.enums import AoStage, ProjectType, TenderNature
from app.models import ImportRun, Project, Tender, TenderEvent, TenderLot

SHEET = "آجال الصفقات"

NATURES = {"عادية": TenderNature.NORMALE, "وفق الإجراءات المبسطة": TenderNature.SIMPLIFIEE,
           "إطارية": TenderNature.CADRE}
ORDINALS = {"الأول": 1, "الاول": 1, "الثاني": 2, "اثاني": 2, "الثالث": 3, "الرابع": 4, "الخامس": 5}

# column -> (phase, kind, level)  level: "tender" = first row only, "lot" = every lot row
EVENT_COLUMNS: dict[str, tuple[AoStage, str, str]] = {
    "L": (AoStage.PLAN, "plan_insertion", "tender"),
    "N": (AoStage.PUBLICATION, "tuneps_insertion", "tender"),
    "O": (AoStage.OUVERTURE, "opening", "tender"),
    "Q": (AoStage.EVALUATION, "sent_to_evaluation", "tender"),
    "S": (AoStage.EVALUATION, "evaluation_report_received", "tender"),
    "AB": (AoStage.CONTROLE_CM, "cm_submission", "lot"),
    "AF": (AoStage.CONSEIL_ADMIN, "ca_decision", "lot"),
    "AH": (AoStage.CONTRAT_SIGNE, "pdg_signature", "lot"),
    "AI": (AoStage.CONTRAT_SIGNE, "finance_registration", "lot"),
}

_REF = re.compile(r"\b(\d{1,2}/\d{4})\b")
_LOT_NUM = re.compile(r"القسط\s*(\d+)")
_DATE_IN_TEXT = re.compile(r"(\d{2})/(\d{2})/(\d{4})")
_WINNER = re.compile(r"صاحب الصفقة\s*:\s*(.*?)\s*في انتظار ابرام العقد")


@dataclass
class Result:
    run_id: int = 0
    tenders: int = 0
    launched: int = 0
    lots: int = 0
    events: int = 0
    projects: int = 0
    snapshot_date: Optional[date] = None
    warnings: list[str] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        return {"tenders": self.tenders, "launched": self.launched, "lots": self.lots,
                "events": self.events, "projects": self.projects}


# ---------- cell readers ----------


def clean_text(v: Any) -> Optional[str]:
    if v is None:
        return None
    s = " ".join(str(v).split())
    return s or None


def parse_datetime(v: Any) -> tuple[Optional[datetime], Optional[str]]:
    """(value, problem). Dates before 2000 are formula leftovers in this sheet, not real dates."""
    if v is None or v == "":
        return None, None
    if isinstance(v, datetime):
        dt = v
    elif isinstance(v, date):
        dt = datetime(v.year, v.month, v.day)
    else:
        s = " ".join(str(v).split())
        dt = None
        for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d"):
            try:
                dt = datetime.strptime(s, fmt)
                break
            except ValueError:
                continue
        if dt is None:
            return None, f"date illisible: {s!r}"
    if dt.year < 2000:
        return None, f"date invalide ({dt.date().isoformat()}, reste de formule)"
    return dt, None


def parse_amount(v: Any) -> Optional[float]:
    if isinstance(v, (int, float)):
        return float(v) if v else None
    s = clean_text(v)
    if not s:
        return None
    s = s.replace(" ", "").replace(" ", "")
    if not re.fullmatch(r"\d+(,\d+)?|\d+(\.\d+)?", s):
        return None  # e.g. "غير مثمر"
    return float(s.replace(",", "."))


def parse_int(v: Any) -> Optional[int]:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return int(v)
    s = clean_text(v)
    return int(s) if s and re.fullmatch(r"-?\d+", s) else None


def lot_number(label: Optional[str]) -> Optional[int]:
    if not label or "القسط" not in label:
        return None
    m = _LOT_NUM.search(label)
    if m:
        return int(m.group(1))
    for word, n in ORDINALS.items():
        if word in label:
            return n
    return None


def market_kind(obj: str) -> Optional[str]:
    """Only clear cases. Supervision missions ("مهمة") and others stay None (to be set by a user)."""
    o = obj.strip()
    if o.startswith(("أشغال", "انجاز أشغال", "إنجاز أشغال")):
        return "TRAVAUX"
    if o.startswith("دراسة"):
        return "ETUDES"
    if o.startswith(("اقتناء", "إقتناء")):
        return "FOURNITURES"
    return None


def winner_of(k: Optional[str], ad: Optional[str]) -> Optional[str]:
    if ad and "غير مثمر" not in ad:
        return ad
    if k:
        m = _WINNER.search(k)
        if m and m.group(1).strip():
            return m.group(1).strip()
    return None


# ---------- sheet reading ----------


def _cells(ws: Any, r: int) -> dict[str, Any]:
    return {c.column_letter: c.value for c in ws[r][:38] if c.value not in (None, "")}


def _header_row(ws: Any) -> int:
    for r in range(1, 30):
        if clean_text(ws[f"B{r}"].value) == "N°":
            return r
    raise ValueError("Ligne d'en-tête introuvable (colonne B = « N° »)")


def read_groups(ws: Any) -> list[list[tuple[int, dict[str, Any]]]]:
    """Rows grouped per tender: a row with a number in column B starts a tender, lot rows follow."""
    groups: list[list[tuple[int, dict[str, Any]]]] = []
    empty = 0
    for r in range(_header_row(ws) + 1, ws.max_row + 1):
        row = _cells(ws, r)
        if not row:
            empty += 1
            if empty >= 3 and groups:
                break
            continue
        empty = 0
        if isinstance(row.get("B"), (int, float)):
            groups.append([(r, row)])
        elif groups and "القسط" in str(row.get("C", "")):
            groups[-1].append((r, row))
    return groups


def snapshot_date(ws: Any) -> Optional[date]:
    """The sheet says "لم يرد إلى غاية هذا التاريخ 16/11/2026": the date the table was last updated."""
    for r in range(1, ws.max_row + 1):
        v = ws[f"H{r}"].value
        if isinstance(v, str) and "غاية هذا التاريخ" in v:
            m = _DATE_IN_TEXT.search(v)
            if m:
                return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    return None


def tender_stage(tender: Tender, events: list[TenderEvent], snap: Optional[date]) -> AoStage:
    statuses = [lot.status for lot in tender.lots]
    if statuses and all(s == "INFRUCTUEUX" for s in statuses):
        return AoStage.INFRUCTUEUX
    if "CONTRAT_SIGNE" in statuses:
        return AoStage.CONTRAT_SIGNE
    if "ATTRIBUE_ATTENTE_CONTRAT" in statuses:
        return AoStage.ATTRIBUE
    kinds = {e.kind: e for e in events if e.date}
    if "ca_decision" in kinds:
        return AoStage.CONSEIL_ADMIN
    if "cm_submission" in kinds:
        return AoStage.CONTROLE_CM
    if "sent_to_evaluation" in kinds:
        return AoStage.EVALUATION
    opening = kinds.get("opening")
    if opening and (snap is None or opening.date.date() <= snap):
        return AoStage.OUVERTURE
    if "tuneps_insertion" in kinds:
        return AoStage.PUBLICATION
    return AoStage.PLAN


# ---------- import ----------


def import_workbook(db: Session, path: Path, user_id: Optional[int] = None) -> Result:
    data = path.read_bytes()
    wb = openpyxl.load_workbook(path, data_only=True)
    if SHEET not in wb.sheetnames:
        raise ValueError(f"Feuille « {SHEET} » introuvable")
    ws = wb[SHEET]
    res = Result(snapshot_date=snapshot_date(ws))
    run = ImportRun(file_name=path.name, sheet=SHEET, sha256=hashlib.sha256(data).hexdigest(),
                    snapshot_date=res.snapshot_date, imported_by=user_id)
    db.add(run)
    db.flush()
    res.run_id = run.id

    for group in read_groups(ws):
        _import_tender(db, path.name, run.id, group, res)

    run.counts = res.counts()
    run.warnings = res.warnings
    audit(db, user_id, "excel.import", "import_run", run.id,
          after={"file": path.name, "counts": res.counts(), "warnings": len(res.warnings)})
    db.commit()
    return res


def _date_event(tender: Tender, lot: Optional[TenderLot], col: str, r: int, row: dict[str, Any],
                res: Result) -> Optional[TenderEvent]:
    raw = row.get(col)
    if raw in (None, ""):
        return None
    phase, kind, _ = EVENT_COLUMNS[col]
    if col == "L" and "غير مبرمج" in str(raw):  # "not in the annual plan": a fact (art. 8 check), not a bad cell
        res.warnings.append(f"L{r} ({tender.ref}) : marché non inscrit au plan prévisionnel (« {clean_text(raw)} »)")
        return TenderEvent(tender_id=tender.id, phase=phase, kind="not_in_plan", date=None,
                           raw_value=clean_text(raw), source_cell=f"L{r}")
    dt, problem = parse_datetime(raw)
    if problem:
        res.warnings.append(f"{col}{r} ({tender.ref or 'N° ' + str(tender.plan_no)}, {kind}) : {problem}")
        return None
    return TenderEvent(tender_id=tender.id, lot_id=lot.id if lot else None, phase=phase, kind=kind, date=dt,
                       raw_value=clean_text(raw), source_cell=f"{col}{r}")


def _import_tender(db: Session, file_name: str, run_id: int, group: list[tuple[int, dict[str, Any]]],
                   res: Result) -> None:
    r0, first = group[0]
    plan_no = int(first["B"])
    ref_m = _REF.search(str(first.get("C", "")))
    obj = clean_text(first.get("D")) or clean_text(first.get("AL")) or "(objet non renseigné)"
    progress = " | ".join(t for t in (clean_text(first.get(c)) for c in "HIJK") if t)

    tender = db.scalar(select(Tender).where(Tender.plan_no == plan_no))
    if tender is None:
        tender = Tender(plan_no=plan_no, object=obj)
        db.add(tender)
    tender.ref = ref_m.group(1) if ref_m else None
    tender.object = obj
    tender.nature = NATURES.get(clean_text(first.get("F")) or "", TenderNature.INCONNUE)
    tender.market_kind = market_kind(obj)
    tender.progress_text = progress or None
    tender.contract_days = parse_int(first.get("G"))
    tender.dg_authorization_required = {"Oui": True, "Non": False}.get(clean_text(first.get("U")) or "")
    tender.source_file, tender.source_row, tender.import_run_id = file_name, r0, run_id
    validity, problem = parse_datetime(first.get("Y"))
    tender.validity_deadline = validity.date() if validity else None
    if problem and tender.ref:
        res.warnings.append(f"Y{r0} ({tender.ref}, validité J120) : {problem}")
    db.flush()

    for e in list(tender.events):
        db.delete(e)
    db.flush()
    res.tenders += 1
    launched = tender.ref is not None
    res.launched += int(launched)

    events: list[TenderEvent] = []
    for col, (_, _, level) in EVENT_COLUMNS.items():
        if level == "tender" and (launched or col == "L"):
            ev = _date_event(tender, None, col, r0, first, res)
            if ev:
                events.append(ev)

    if launched:
        multi = len(group) > 1 or lot_number(clean_text(first.get("C"))) is not None
        for r, row in group:
            lot = _upsert_lot(db, tender, r, row, multi)
            res.lots += 1
            for col, (_, _, level) in EVENT_COLUMNS.items():
                if level == "lot":
                    ev = _date_event(tender, lot, col, r, row, res)
                    if ev:
                        events.append(ev)
            if lot.winner:
                res.projects += _upsert_project(db, tender, lot)

    db.add_all(events)
    db.flush()
    res.events += len(events)
    db.refresh(tender)
    tender.stage = tender_stage(tender, events, res.snapshot_date)


def _upsert_lot(db: Session, tender: Tender, r: int, row: dict[str, Any], multi: bool) -> TenderLot:
    label = clean_text(row.get("C"))
    no = lot_number(label) if multi else None
    lot = db.scalar(select(TenderLot).where(TenderLot.tender_id == tender.id, TenderLot.lot_no.is_(no))
                    if no is None else
                    select(TenderLot).where(TenderLot.tender_id == tender.id, TenderLot.lot_no == no))
    if lot is None:
        lot = TenderLot(tender_id=tender.id, lot_no=no, status="EN_COURS")
        db.add(lot)
    k, ad = clean_text(row.get("K")), clean_text(row.get("AD"))
    lot.label, lot.source_row = label, r
    lot.winner = winner_of(k, ad)
    lot.amount_dt = parse_amount(row.get("AJ"))
    lot.cm_number, lot.cm_observation = clean_text(row.get("AA")), clean_text(row.get("AC"))
    lot.ca_number, lot.ca_observation = clean_text(row.get("AE")), clean_text(row.get("AG"))
    if (k and "غير مثمر" in k) or (ad and "غير مثمر" in ad):
        lot.status = "INFRUCTUEUX"
    elif lot.winner and parse_datetime(row.get("AH"))[0]:
        lot.status = "CONTRAT_SIGNE"
    elif lot.winner:
        lot.status = "ATTRIBUE_ATTENTE_CONTRAT"
    else:
        lot.status = "EN_COURS"
    db.flush()
    return lot


def _upsert_project(db: Session, tender: Tender, lot: TenderLot) -> int:
    """One ENTREPRENEUR project per awarded lot. Returns 1 if created."""
    project = db.scalar(select(Project).where(Project.lot_id == lot.id))
    created = project is None
    if created:
        project = Project(type=ProjectType.ENTREPRENEUR, lot_id=lot.id, title="")
        db.add(project)
    project.tender_id = tender.id
    project.title = tender.object + (f" — lot {lot.lot_no}" if lot.lot_no else "")
    project.company = lot.winner
    project.contract_amount = lot.amount_dt
    project.status = "EN_COURS" if lot.status == "CONTRAT_SIGNE" else "EN_ATTENTE_CONTRAT"
    db.flush()
    return int(created)
