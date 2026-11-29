"""Step 2: role checks on the server, CRUD, audit rows."""
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import REPO_ROOT
from app.enums import Role

XLSX = REPO_ROOT / "docs" / "as .xlsx"
SA, DG, AG = Role.SUPER_ADMIN, Role.ADMIN_DG, Role.AGENT_AFI


def h(users, role):
    return users[role]["headers"]


def import_real(client: TestClient, users) -> dict:
    with open(XLSX, "rb") as f:
        r = client.post("/kb/import-excel", headers=h(users, SA), files={"file": (Path(XLSX).name, f)})
    assert r.status_code == 200, r.text
    return r.json()


def rule_id(client, users, code) -> int:
    rules = client.get("/deadline-rules", headers=h(users, DG)).json()
    return next(r["id"] for r in rules if r["code"] == code)


def audit_actions(client, users) -> list[str]:
    return [a["action"] for a in client.get("/audit?page_size=200", headers=h(users, SA)).json()["items"]]


# ---------- access per role ----------


def test_agent_forbidden_on_admin_writes(client, users) -> None:
    hd = h(users, AG)
    assert client.post("/kb/import-excel", headers=hd, files={"file": ("a.xlsx", b"x")}).status_code == 403
    assert client.post("/tenders", headers=hd, json={"object": "Travaux test"}).status_code == 403
    assert client.post("/projects", headers=hd, json={"type": "INVESTISSEUR", "title": "abc",
                                                       "investor": "X"}).status_code == 403
    assert client.post("/kb/sources", headers=hd, json={}).status_code == 403
    assert client.post("/kb/sources/1/publish", headers=hd).status_code == 403
    assert client.post("/deadline-rules/1/activate", headers=hd,
                       json={"note_ref": "N1", "note_date": "2026-01-01"}).status_code == 403
    assert client.get("/audit", headers=hd).status_code == 403
    assert client.get("/users", headers=hd).status_code == 403


def test_dg_cannot_import_or_publish(client, users) -> None:
    hd = h(users, DG)
    assert client.post("/tenders", headers=hd, json={"object": "Travaux test"}).status_code == 403
    assert client.post("/kb/sources/1/publish", headers=hd).status_code == 403
    assert client.get("/audit", headers=hd).status_code == 403
    agents = client.get("/users?role=AGENT_AFI", headers=hd).json()
    assert [u["role"] for u in agents] == ["AGENT_AFI"]


def test_reading_needs_login(client) -> None:
    assert client.get("/tenders").status_code == 401
    assert client.get("/projects").json() == {"error": "Connexion requise"}


# ---------- tenders + import ----------


def test_import_route_and_tender_list(client, users) -> None:
    res = import_real(client, users)
    assert res["counts"] == {"tenders": 38, "launched": 22, "lots": 35, "events": 154, "projects": 15}
    assert res["snapshot_date"] == "2026-11-16"
    assert client.get("/tenders", headers=h(users, AG)).status_code == 403  # tender plan: managers only
    page = client.get("/tenders?stage=ATTRIBUE&page_size=50", headers=h(users, DG)).json()
    assert page["total"] == 11 and all(t["stage"] == "ATTRIBUE" for t in page["items"])
    t = next(t for t in client.get("/tenders?q=14/2026", headers=h(users, DG)).json()["items"])
    detail = client.get(f"/tenders/{t['id']}", headers=h(users, DG)).json()
    lot2 = next(lot for lot in detail["lots"] if lot["lot_no"] == 2)
    assert lot2["project_id"] is not None and lot2["amount_dt"] == 123819.738
    assert all("source_cell" in e for e in detail["events"])
    assert "excel.import" in audit_actions(client, users)


def test_import_rejects_non_xlsx(client, users) -> None:
    r = client.post("/kb/import-excel", headers=h(users, SA), files={"file": ("a.csv", b"x")})
    assert r.status_code == 422
    r = client.post("/kb/import-excel", headers=h(users, SA), files={"file": ("a.xlsx", b"not excel")})
    assert r.status_code == 422 and r.json() == {"error": "Fichier Excel illisible"}


def test_tender_create_update_audited(client, users) -> None:
    hd = h(users, SA)
    r = client.post("/tenders", headers=hd, json={"object": "Travaux d'aménagement test", "ref": "99/2026",
                                                  "market_kind": "TRAVAUX"})
    assert r.status_code == 201
    tid = r.json()["id"]
    assert client.post("/tenders", headers=hd, json={"object": "Autre", "ref": "99/2026"}).status_code == 409
    r = client.patch(f"/tenders/{tid}", headers=hd, json={"stage": "PUBLICATION"})
    assert r.json()["stage"] == "PUBLICATION"
    rows = client.get(f"/audit?entity_type=tender&entity_id={tid}", headers=hd).json()["items"]
    upd = next(a for a in rows if a["action"] == "tender.update")
    assert upd["before_after"] == {"before": {"stage": "PLAN"}, "after": {"stage": "PUBLICATION"}}
    assert client.get("/tenders/9999", headers=hd).status_code == 404


# ---------- projects + milestones ----------


def test_dg_creates_investor_project_with_milestones(client, users) -> None:
    hd = h(users, DG)
    bad = client.post("/projects", headers=hd, json={"type": "INVESTISSEUR", "title": "Acquisition lot 12"})
    assert bad.status_code == 422  # investor required
    r = client.post("/projects", headers=hd, json={"type": "INVESTISSEUR", "title": "Acquisition lot 12",
                                                   "investor": "Société Test", "file_ref": "DOS-1"})
    assert r.status_code == 201
    pid = r.json()["id"]
    # manual deadline
    m1 = client.post(f"/projects/{pid}/milestones", headers=hd,
                     json={"title": "Dépôt du permis de bâtir", "deadline": "2026-12-31",
                           "responsible_id": users[AG]["id"]}).json()
    assert m1["calculation"] == "Échéance 2026-12-31 saisie manuellement" and m1["responsible"]["id"] == users[AG]["id"]
    # deadline from a rule: art. 72, 20 calendar days
    rid = rule_id(client, users, "AVIS_CM_20")
    m2 = client.post(f"/projects/{pid}/milestones", headers=hd,
                     json={"title": "Avis de la commission", "rule_id": rid, "trigger_date": "2026-11-02"}).json()
    assert m2["deadline"] == "2026-11-22" and "art. 72" in m2["calculation"]
    p = client.get(f"/projects/{pid}", headers=h(users, AG)).json()
    assert p["milestones"][0]["title"] == "Dépôt du permis de bâtir" and p["progress_pct"] == 0


def test_working_day_rule_and_inactive_rule(client, users) -> None:
    hd = h(users, SA)
    pid = client.post("/projects", headers=hd, json={"type": "ENTREPRENEUR", "title": "Travaux X",
                                                     "company": "Entreprise Y"}).json()["id"]
    # 3 working days BEFORE an opening on Monday 2026-11-23 -> Wednesday 2026-11-18
    rid = rule_id(client, users, "CONVOCATION_OUVERTURE_3JO")
    m = client.post(f"/projects/{pid}/milestones", headers=hd,
                    json={"title": "Convocation", "rule_id": rid, "trigger_date": "2026-11-23"}).json()
    assert m["deadline"] == "2026-11-18" and "jours fériés non paramétrés" in m["calculation"]
    # internal 15-day rule is inactive until a DG note is validated
    rid15 = rule_id(client, users, "EVALUATION_INTERNE_15")
    r = client.post(f"/projects/{pid}/milestones", headers=hd,
                    json={"title": "Évaluation", "rule_id": rid15, "trigger_date": "2026-11-23"})
    assert r.status_code == 422
    r = client.post(f"/deadline-rules/{rid15}/activate", headers=hd,
                    json={"note_ref": "Note DG n° 12", "note_date": "2026-11-20"})
    assert r.json()["active"] is True and r.json()["note_ref"] == "Note DG n° 12"
    # a decree rule cannot be "activated" by a note
    assert client.post(f"/deadline-rules/{rid}/activate", headers=hd,
                       json={"note_ref": "x12", "note_date": "2026-11-20"}).status_code == 422


def test_extend_milestone_needs_document_and_is_audited(client, users) -> None:
    hd = h(users, DG)
    pid = client.post("/projects", headers=hd, json={"type": "INVESTISSEUR", "title": "Acquisition Z",
                                                     "investor": "Inv"}).json()["id"]
    mid = client.post(f"/projects/{pid}/milestones", headers=hd,
                      json={"title": "Démarrage", "deadline": "2026-12-01"}).json()["id"]
    assert client.post(f"/milestones/{mid}/extend", headers=hd,
                       json={"new_deadline": "2027-01-15", "reason": "Retard"}).status_code == 422
    assert client.post(f"/milestones/{mid}/extend", headers=hd,
                       json={"new_deadline": "2026-11-01", "reason": "Retard foncier",
                             "document_ref": "Courrier 45"}).status_code == 422
    m = client.post(f"/milestones/{mid}/extend", headers=hd,
                    json={"new_deadline": "2027-01-15", "reason": "Retard foncier",
                          "document_ref": "Courrier n° 45 du 20/11/2026"}).json()
    assert m["deadline"] == "2027-01-15" and m["extensions"][0]["old_deadline"] == "2026-12-01"
    assert "milestone.extend" in audit_actions(client, users)


def test_days_late_uses_today(client, users, monkeypatch) -> None:
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "majed_today", "2026-12-11")
    hd = h(users, DG)
    pid = client.post("/projects", headers=hd, json={"type": "INVESTISSEUR", "title": "Acq",
                                                     "investor": "Inv"}).json()["id"]
    m = client.post(f"/projects/{pid}/milestones", headers=hd,
                    json={"title": "Paiement", "deadline": "2026-12-01"}).json()
    assert m["days_late"] == 10
    assert client.get(f"/projects/{pid}", headers=hd).json()["late_milestones"] == 1


# ---------- KB sources ----------


def test_source_draft_then_publish(client, users) -> None:
    hd = h(users, SA)
    body = {"title": "Décret 2014-1039 portant réglementation des marchés publics", "ref": "Décret n° 2014-1039",
            "rank": "REGLEMENTAIRE", "status": "EN_VIGUEUR", "version": "texte initial, JORT n° 22",
            "effective_date": "2014-03-18"}
    d = client.post("/kb/sources", headers=hd, json=body).json()
    assert d["publish_status"] == "DRAFT"
    d2 = client.post("/kb/sources", headers=hd, json={**body, "version": "modifié", "replaces_id": d["id"]}).json()
    p = client.post(f"/kb/sources/{d2['id']}/publish", headers=hd).json()
    assert p["publish_status"] == "PUBLISHED" and p["validated_by"] == users[SA]["id"]
    old = client.get(f"/kb/sources/{d['id']}", headers=hd).json()
    assert old["status"] == "MODIFIE"
    assert client.post(f"/kb/sources/{d2['id']}/publish", headers=hd).status_code == 409
    listed = client.get("/kb/sources?publish_status=PUBLISHED", headers=hd).json()
    assert listed["total"] == 1
    assert client.get("/kb/sources", headers=h(users, AG)).status_code == 403  # legal base: Super Admin page
