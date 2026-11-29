"""Step 4: deadline engine, alerts, art. 50 (acceptance 8-10, BF04, BF05)."""
from datetime import date

import pytest

from app.clock import add_days
from app.config import REPO_ROOT, get_settings
from app.deadlines import due_levels
from app.enums import AlertLevel as L, DayUnit, Role
from app.thresholds import ThresholdNature as N, threshold_check

SA, DG, AG = Role.SUPER_ADMIN, Role.ADMIN_DG, Role.AGENT_AFI
XLSX = REPO_ROOT / "docs" / "as .xlsx"


def h(users, role):
    return users[role]["headers"]


@pytest.fixture()
def on_day(monkeypatch):
    def set_day(d: str) -> None:
        monkeypatch.setattr(get_settings(), "majed_today", d)
    return set_day


# ---------- art. 50 at every bound ----------


@pytest.mark.parametrize("nature,lo,hi", [(N.TRAVAUX, 200_000, 500_000), (N.ETUDES_INFO, 100_000, 200_000),
                                          (N.FOURNITURES_INFO, 100_000, 200_000),
                                          (N.FOURNITURES, 100_000, 300_000), (N.ETUDES, 50_000, 100_000)])
def test_art50_bounds(nature, lo, hi) -> None:
    assert threshold_check(nature, lo - 0.001)["position"] == "SOUS_SEUIL"
    assert threshold_check(nature, lo)["eligible"] is True
    assert threshold_check(nature, hi)["eligible"] is True
    over = threshold_check(nature, hi + 0.001)
    assert over["eligible"] is False and over["position"] == "AU_DESSUS"
    assert over["article"] == "art. 50" and "2014-1039" in over["version"] and "consolidée" in over["warning"]


def test_art50_commissions_not_confused() -> None:
    assert "commission d'achats" in threshold_check(N.TRAVAUX, 300_000)["commission"].lower()
    assert "art. 51" in threshold_check(N.TRAVAUX, 300_000)["commission"]
    assert "appel d'offres" in threshold_check(N.TRAVAUX, 600_000)["commission"]


def test_threshold_route(client, users) -> None:
    r = client.post("/tools/threshold-check", headers=h(users, AG), json={"nature": "ETUDES", "amount_ttc": 75000})
    assert r.json()["eligible"] is True and r.json()["range"] == {"min": 50000, "max": 100000}
    assert client.post("/tools/threshold-check", headers=h(users, AG),
                       json={"nature": "AUTRE", "amount_ttc": 1}).status_code == 422


# ---------- day counting + levels ----------


def test_working_vs_calendar_days() -> None:
    fri = date(2026, 11, 20)
    assert add_days(fri, 3, DayUnit.CALENDAR) == date(2026, 11, 23)
    assert add_days(fri, 3, DayUnit.WORKING) == date(2026, 11, 25)  # skips Sat + Sun
    assert add_days(date(2026, 8, 19), 15, DayUnit.WORKING) == date(2026, 9, 9)


def test_art104_90_then_20() -> None:
    reception = date(2026, 1, 15)
    submit = add_days(reception, 90, DayUnit.CALENDAR)
    assert submit == date(2026, 4, 15)
    assert add_days(submit, 20, DayUnit.CALENDAR) == date(2026, 5, 5)


def test_levels() -> None:
    d = date(2026, 12, 10)
    assert due_levels(d, date(2026, 12, 4)) == []
    assert due_levels(d, date(2026, 12, 5)) == [L.T_MINUS_5]
    assert due_levels(d, date(2026, 12, 10)) == [L.T]
    assert due_levels(d, date(2026, 12, 15)) == [L.T, L.T_PLUS_5]
    assert due_levels(d, date(2026, 12, 15), indicative=True) == [L.T]


# ---------- alerts on project milestones ----------


def make_milestone(client, users, deadline="2026-12-10") -> tuple[int, int]:
    hd = h(users, DG)
    pid = client.post("/projects", headers=hd, json={"type": "INVESTISSEUR", "title": "Acquisition lot 7",
                                                     "investor": "Investisseur A"}).json()["id"]
    mid = client.post(f"/projects/{pid}/milestones", headers=hd,
                      json={"title": "Dépôt du permis", "deadline": deadline,
                            "responsible_id": users[AG]["id"]}).json()["id"]
    return pid, mid


def alerts(client, users, role=AG, **q) -> list[dict]:
    qs = "&".join(f"{k}={v}" for k, v in q.items())
    return client.get(f"/alerts?page_size=200&{qs}", headers=h(users, role)).json()["items"]


def recompute(client, users) -> dict:
    return client.post("/alerts/recompute", headers=h(users, DG)).json()


def test_t_minus_5_created_once(client, users, on_day) -> None:
    on_day("2026-12-05")
    _, mid = make_milestone(client, users)
    assert [a["level"] for a in alerts(client, users)] == ["T_MINUS_5"]
    assert recompute(client, users) == {"created": 0, "closed": 0}  # idempotent
    a = alerts(client, users)[0]
    assert a["responsible"]["id"] == users[AG]["id"] and "2026-12-10" in a["calculation"]
    assert client.post("/alerts/recompute", headers=h(users, AG)).status_code == 403


def test_escalation_and_submitted_does_not_stop(client, users, on_day) -> None:
    on_day("2026-12-05")
    _, mid = make_milestone(client, users)
    client.post("/declarations", headers=h(users, AG), json={"milestone_id": mid, "description": "Permis déposé"})
    on_day("2026-12-16")
    recompute(client, users)
    levels = sorted(a["level"] for a in alerts(client, users, status="OPEN"))
    assert levels == ["T", "T_MINUS_5", "T_PLUS_5"]
    late = next(a for a in alerts(client, users) if a["level"] == "T_PLUS_5")
    assert late["days_late"] == 6
    # an open milestone's alert cannot be closed by hand
    assert client.patch(f"/alerts/{late['id']}", headers=h(users, DG), json={"status": "CLOSED"}).status_code == 409
    r = client.patch(f"/alerts/{late['id']}", headers=h(users, DG), json={"status": "ACKNOWLEDGED"})
    assert r.json()["status"] == "ACKNOWLEDGED"


def test_extension_keeps_history_and_recomputes(client, users, on_day) -> None:
    on_day("2026-12-11")
    _, mid = make_milestone(client, users)
    assert [a["level"] for a in alerts(client, users)] == ["T"]
    client.post(f"/milestones/{mid}/extend", headers=h(users, DG),
                json={"new_deadline": "2026-12-14", "reason": "Retard administratif",
                      "document_ref": "Courrier n° 7 du 10/12/2026"})
    rows = alerts(client, users)
    old = next(a for a in rows if a["deadline"] == "2026-12-10")
    new = next(a for a in rows if a["deadline"] == "2026-12-14")
    assert old["status"] == "CLOSED" and new["level"] == "T_MINUS_5" and new["status"] == "OPEN"


# ---------- real Excel ----------


def test_real_excel_evaluation_delays(client, users, on_day) -> None:
    on_day("2026-11-16")  # date written in the sheet
    with open(XLSX, "rb") as f:
        assert client.post("/kb/import-excel", headers=h(users, SA),
                           files={"file": ("as .xlsx", f)}).status_code == 200
    late = [a for a in alerts(client, users, DG, level="T") if a["rule"]["code"] == "EVALUATION_REF_60"]
    by_ref = {a["tender"]["ref"]: a for a in late}
    assert set(by_ref) == {"11/2026", "12/2026"}
    assert not alerts(client, users, level="T")  # the agent follows projects: tender alerts are not shown to them
    assert by_ref["11/2026"]["days_late"] == 29 and by_ref["12/2026"]["days_late"] == 15  # 89 / 75 days - 60
    assert by_ref["11/2026"]["rule"]["category"] == "REGLEMENTAIRE"
    assert "délai maximum de référence" in by_ref["11/2026"]["calculation"]
    # reminders J120-45 are management indicators, never "late"
    rappel = [a for a in alerts(client, users, DG) if a["rule"]["code"] == "RAPPEL_J120_MOINS_45"]
    assert rappel and all(a["days_late"] == 0 and a["rule"]["category"] == "INDICATIF" for a in rappel)
    # the internal 15-day rule is inactive: no alert until a DG note is validated
    assert not [a for a in alerts(client, users, DG) if a["rule"]["category"] == "INTERNE_AFI"]
    rid = next(r["id"] for r in client.get("/deadline-rules", headers=h(users, SA)).json()
               if r["code"] == "EVALUATION_INTERNE_15")
    client.post(f"/deadline-rules/{rid}/activate", headers=h(users, SA),
                json={"note_ref": "Note DG n° 3/2026", "note_date": "2026-11-10"})
    internal = {a["tender"]["ref"]: a for a in alerts(client, users, DG, category="INTERNE_AFI", level="T")}
    assert set(internal) == {"11/2026", "12/2026"}
    assert internal["11/2026"]["deadline"] == "2026-09-09"  # 19/08 + 15 working days
    assert "délai interne AFI" in internal["11/2026"]["calculation"]
    assert "Note DG n° 3/2026" in internal["11/2026"]["calculation"]
    # dashboard
    assert client.get("/dashboard/summary", headers=h(users, AG)).status_code == 403  # portfolio: managers only
    dash = client.get("/dashboard/summary", headers=h(users, DG)).json()
    assert dash["tenders_by_stage"]["EVALUATION"] == 2 and dash["projects_by_type"]["ENTREPRENEUR"] == 15
    assert dash["data_as_of"] == "2026-11-16" and dash["alerts"]["T"] >= 4
