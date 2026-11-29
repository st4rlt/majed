"""Import of the real AFI tender Excel (docs/as .xlsx) + rule catalogue. In-memory DB."""
import warnings
from datetime import date, datetime
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.config import REPO_ROOT
from app.db import Base, create_all, engine, new_session
from app.enums import AoStage, DayUnit, DeadlineCategory, ProjectType, TenderNature
from app.excel_import import import_workbook, lot_number, market_kind, parse_amount, parse_datetime, winner_of
from app.models import AuditLog, DeadlineRule, Project, Tender, TenderEvent, TenderLot
from app.rules import seed_rules

XLSX = REPO_ROOT / "docs" / "as .xlsx"
warnings.filterwarnings("ignore", module="openpyxl")


@pytest.fixture()
def db():
    create_all()
    with new_session() as s:
        yield s
    Base.metadata.drop_all(engine())


@pytest.fixture()
def imported(db):
    seed_rules(db)
    res = import_workbook(db, Path(XLSX))
    return db, res


def tender(db, ref: str) -> Tender:
    return db.scalar(select(Tender).where(Tender.ref == ref))


# ---------- helpers ----------


def test_parse_datetime() -> None:
    assert parse_datetime("25/05/2026 09:30")[0] == datetime(2026, 5, 25, 9, 30)
    assert parse_datetime("09/06/2026  09:30")[0] == datetime(2026, 6, 9, 9, 30)
    dt, problem = parse_datetime(datetime(1900, 1, 15))
    assert dt is None and "formule" in problem
    assert parse_datetime("/")[0] is None and parse_datetime("/")[1]
    assert parse_datetime(None) == (None, None)


def test_parse_amount_and_lots() -> None:
    assert parse_amount("123819,738") == 123819.738
    assert parse_amount("غير مثمر ") is None
    assert lot_number("القسط 2 04/2026") == 2
    assert lot_number("14/2026 القسط اثاني") == 2
    assert lot_number("11/2026 القسط الثالث") == 3
    assert lot_number("16/2026") is None


def test_winner_and_kind() -> None:
    assert winner_of("صاحب الصفقة: STN في انتظار ابرام العقد", None) == "STN"
    assert winner_of("صاحب الصفقة:  في انتظار ابرام العقد", None) is None  # empty template text
    assert winner_of("قسط غير مثمر", "غير مثمر") is None
    assert market_kind("أشغال تهيئة المنطقة الصناعية برأس المرج") == "TRAVAUX"
    assert market_kind("مهمة إدارة و تنسيق و مراقبة أشغال") is None  # unclear: left to a user


# ---------- real file ----------


def test_counts_and_snapshot(imported) -> None:
    db, res = imported
    assert res.snapshot_date == date(2026, 11, 16)
    assert res.tenders == 38 and res.launched == 22
    assert db.scalar(select(func.count()).select_from(Tender).where(Tender.ref.is_(None))) == 16
    assert res.projects == 15


def test_ao_14_2026_lot_2(imported) -> None:
    db, _ = imported
    t = tender(db, "14/2026")
    assert t.nature == TenderNature.SIMPLIFIEE and t.stage == AoStage.ATTRIBUE
    lots = {lot.lot_no: lot for lot in t.lots}
    assert lots[1].status == "INFRUCTUEUX"
    assert lots[2].winner == "موبيليا الصادق جراية" and lots[2].amount_dt == 123819.738
    assert lots[2].cm_observation == "Approuvé"
    p = db.scalar(select(Project).where(Project.lot_id == lots[2].id))
    assert p.type == ProjectType.ENTREPRENEUR and p.contract_amount == 123819.738
    assert p.status == "EN_ATTENTE_CONTRAT"


def test_stages_from_real_rows(imported) -> None:
    db, _ = imported
    assert tender(db, "09/2026").stage == AoStage.INFRUCTUEUX
    t11 = tender(db, "11/2026")
    assert t11.stage == AoStage.EVALUATION and len(t11.lots) == 3
    kinds = {e.kind: e for e in t11.events}
    assert kinds["sent_to_evaluation"].date == datetime(2026, 8, 19)
    assert "evaluation_report_received" not in kinds
    t16 = tender(db, "16/2026")
    assert t16.stage == AoStage.PUBLICATION  # opening 20/11 is after the sheet date 16/11
    assert {e.kind: e.date for e in t16.events}["opening"] == datetime(2026, 11, 20, 9, 30)
    assert t16.validity_deadline == date(2027, 3, 21)


def test_formula_leftovers_not_imported(imported) -> None:
    db, _ = imported
    old = db.scalar(select(func.count()).select_from(TenderEvent).where(TenderEvent.date < datetime(2000, 1, 1)))
    assert old == 0
    t16 = tender(db, "16/2026")
    assert all(e.kind != "evaluation_report_received" for e in t16.events)


def test_not_in_plan_is_kept_as_fact(imported) -> None:
    db, res = imported
    ev = db.scalar(select(TenderEvent).where(TenderEvent.kind == "not_in_plan"))
    assert ev.raw_value == "غير مبرمج بالمخطط" and ev.source_cell == "L34"
    assert any("non inscrit au plan" in w for w in res.warnings)


def test_every_event_has_source_cell(imported) -> None:
    db, _ = imported
    assert db.scalar(select(func.count()).select_from(TenderEvent).where(TenderEvent.source_cell.is_(None))) == 0


def test_reimport_updates_in_place(imported) -> None:
    db, _ = imported
    before = (db.scalar(select(func.count()).select_from(Tender)), db.scalar(select(func.count()).select_from(TenderLot)),
              db.scalar(select(func.count()).select_from(Project)), db.scalar(select(func.count()).select_from(TenderEvent)))
    res = import_workbook(db, Path(XLSX))
    assert res.projects == 0  # nothing new
    after = (db.scalar(select(func.count()).select_from(Tender)), db.scalar(select(func.count()).select_from(TenderLot)),
             db.scalar(select(func.count()).select_from(Project)), db.scalar(select(func.count()).select_from(TenderEvent)))
    assert before == after


def test_import_is_audited(imported) -> None:
    db, _ = imported
    assert db.scalar(select(AuditLog).where(AuditLog.action == "excel.import")) is not None


def test_rule_catalogue(imported) -> None:
    db, _ = imported
    rules = {r.code: r for r in db.scalars(select(DeadlineRule))}
    internal = rules["EVALUATION_INTERNE_15"]
    assert internal.category == DeadlineCategory.INTERNE_AFI and internal.active is False
    assert internal.unit == DayUnit.WORKING and internal.article is None
    assert rules["AVIS_CM_20"].article == "art. 72" and rules["AVIS_CM_20"].days == 20
    assert rules["CONVOCATION_OUVERTURE_3JO"].unit == DayUnit.WORKING
    assert (rules["REGLEMENT_DEFINITIF_90"].days, rules["REGLEMENT_DEFINITIF_EXAMEN_20"].days) == (90, 20)
    assert rules["RAPPEL_J120_MOINS_45"].category == DeadlineCategory.INDICATIF
    for r in rules.values():  # every legal rule cites an article and the decree version
        if r.category == DeadlineCategory.REGLEMENTAIRE:
            assert r.article and r.version
    assert seed_rules(db) == 0  # idempotent
