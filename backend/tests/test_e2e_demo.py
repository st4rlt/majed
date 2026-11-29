"""Step 6: the demo path end to end, over the HTTP API, on the real AFI sheet (docs/as .xlsx).

1. Super Admin imports the Excel -> tenders, stages, awarded lots become Entrepreneur projects.
2. DG dashboard: AO 11/2026 late on the art. 8 reference (REGLEMENTAIRE), J120 reminders (INDICATIF);
   once the Super Admin activates the internal 15-day rule with a DG note, its alert is labelled INTERNE_AFI.
3. DG adds a milestone on the AO 14/2026 lot 2 project; a declaration is submitted; DG assigns the check.
4. Agent: start review -> "Analyse IA" (draft, moves nothing) -> report -> send to the Super Admin.
5. Super Admin approves -> milestone DONE -> dashboard and chat tools show it as VALIDE.
6. Chat: the demo questions route to the right tools (scripted LLM; the real model is run separately).
7. DG creates an Investisseur project with its own steps.
"""
import asyncio
import json

import pytest
from langchain_core.messages import AIMessage

from agent import graph, tools
from app.auth import hash_password, make_token
from app.config import REPO_ROOT
from app.db import new_session
from app.enums import Role
from app.models import User

SA, DG, AG = Role.SUPER_ADMIN, Role.ADMIN_DG, Role.AGENT_AFI
XLSX = REPO_ROOT / "docs" / "as .xlsx"


def h(users, role):
    return users[role]["headers"]


@pytest.fixture()
def submitter(users) -> dict:
    """A second AFI agent who declares (the verifier can never be the submitter)."""
    with new_session() as db:
        u = User(email="declarant@test.tn", name="Agent Déclarant", role=AG, password_hash=hash_password("x-password-1"))
        db.add(u)
        db.commit()
        return {"id": u.id, "headers": {"Authorization": f"Bearer {make_token(u.id)}"}}


class FakeLLM:
    def __init__(self, replies):
        self.replies = list(replies)

    def invoke(self, messages):
        return self.replies.pop(0)


def call(name, args):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": "c1", "type": "tool_call"}])


def test_demo_path(client, users, submitter, monkeypatch) -> None:
    sa, dg, ag = h(users, SA), h(users, DG), h(users, AG)

    # 1. import
    with open(XLSX, "rb") as f:
        r = client.post("/kb/import-excel", headers=sa, files={"file": ("as .xlsx", f)})
    assert r.status_code == 200, r.text
    imp = r.json()
    assert imp["snapshot_date"] == "2026-11-16" and imp["counts"]["projects"] == 15
    assert client.post("/kb/import-excel", headers=dg, files={"file": ("x.xlsx", b"x")}).status_code == 403

    # 2. dashboard + alerts
    dash = client.get("/dashboard/summary", headers=dg).json()
    assert dash["tenders_by_stage"]["EVALUATION"] == 2 and dash["late_milestones"] >= 2
    ao11 = client.get("/tenders?q=11/2026", headers=dg).json()["items"][0]
    alerts = client.get(f"/alerts?tender_id={ao11['id']}&page_size=50", headers=dg).json()["items"]
    cats = {a["rule"]["code"]: a for a in alerts if a["rule"]}
    assert cats["EVALUATION_REF_60"]["rule"]["category"] == "REGLEMENTAIRE" and cats["EVALUATION_REF_60"]["days_late"] > 0
    assert "art. 8" in cats["EVALUATION_REF_60"]["calculation"]
    j120 = [a for a in alerts if a["rule"] and a["rule"]["category"] == "INDICATIF"]
    assert j120 and all(a["days_late"] == 0 for a in j120)  # a reminder is never "late"
    assert "EVALUATION_INTERNE_15" not in cats  # internal rule inactive until a DG note is validated

    rules = client.get("/deadline-rules", headers=sa).json()
    internal = next(x for x in rules if x["code"] == "EVALUATION_INTERNE_15")
    assert client.post(f"/deadline-rules/{internal['id']}/activate", headers=dg,
                       json={"note_ref": "Note DG 12/2026", "note_date": "2026-11-20"}).status_code == 403
    assert client.post(f"/deadline-rules/{internal['id']}/activate", headers=sa,
                       json={"note_ref": "Note DG 12/2026", "note_date": "2026-11-20"}).status_code == 200
    alerts = client.get(f"/alerts?tender_id={ao11['id']}&category=INTERNE_AFI", headers=dg).json()["items"]
    assert alerts and alerts[0]["rule"]["category"] == "INTERNE_AFI"
    assert "ouvrables" in alerts[0]["calculation"]  # 15 working days, never presented as a legal delay

    # 3. milestone on the AO 14/2026 lot 2 project + declaration + assignment
    ao14 = client.get("/tenders?q=14/2026", headers=dg).json()["items"][0]
    lot2 = next(lot for lot in client.get(f"/tenders/{ao14['id']}", headers=dg).json()["lots"] if lot["lot_no"] == 2)
    pid = lot2["project_id"]
    project = client.get(f"/projects/{pid}", headers=dg).json()
    assert project["type"] == "ENTREPRENEUR" and project["company"]
    r = client.post(f"/projects/{pid}/milestones", headers=dg,
                    json={"title": "Signature du contrat et ordre de service", "deadline": "2026-12-15"})
    assert r.status_code == 201, r.text
    mid = r.json()["id"]
    r = client.post("/declarations", headers=submitter["headers"], json={
        "milestone_id": mid, "description": "Contrat signé par le PDG le 25/11/2026, ordre de service notifié.",
        "attachments": [{"name": "Contrat signé", "ref": "CTR-14-2026-L2"}, {"name": "Ordre de service", "ref": "OS-2026-118"}]})
    assert r.status_code == 201, r.text
    decl = r.json()
    p = client.get(f"/projects/{pid}", headers=dg).json()
    assert next(m for m in p["milestones"] if m["id"] == mid)["status"] == "OPEN"  # a declaration closes nothing
    r = client.post("/tasks", headers=dg, json={"entity_type": "declaration", "entity_id": decl["id"],
                                                "assigned_to": users[AG]["id"], "priority": "HIGH",
                                                "due_date": "2026-12-05", "instructions": "Vérifier contrat et OS"})
    assert r.status_code == 201, r.text
    assert client.get("/tasks", headers=ag).json()["total"] == 1

    # 4. agent: review, AI draft, report, send
    from agent import analysis
    from app import routes_workflow

    class AiLLM:
        def invoke(self, messages):
            class Msg:
                content = json.dumps({"constat": "Contrat et OS cités", "preuves": ["CTR-14-2026-L2"], "references": [],
                                      "confiance": 0.9, "elements_manquants": ["Enregistrement aux finances"],
                                      "recommandation": "Vérifier l'enregistrement"})
            return Msg()

    monkeypatch.setattr(analysis, "get_llm", lambda: AiLLM())
    monkeypatch.setattr(routes_workflow, "llm_ready", lambda: True)
    assert client.post(f"/declarations/{decl['id']}/start-review", headers=ag).status_code == 200
    ai = client.post(f"/declarations/{decl['id']}/ai-analysis", headers=ag).json()
    assert ai["label"] == "RECOMMANDATION_IA" and ai["confiance"] <= 0.7
    assert client.get(f"/declarations/{decl['id']}", headers=ag).json()["status"] == "UNDER_REVIEW"  # AI moved nothing
    r = client.post(f"/declarations/{decl['id']}/report", headers=ag, json={
        "verdict": "VERIFIED", "observations": "Contrat et OS conformes ; enregistrement à suivre.", "missing": []})
    assert r.json()["status"] == "VERIFIED"
    assert client.post(f"/declarations/{decl['id']}/send", headers=ag).json()["status"] == "PENDING_SUPER_ADMIN_APPROVAL"
    assert client.get("/dashboard/summary", headers=sa).json()["pending_approvals"] == 1

    # 5. Super Admin approves -> milestone DONE -> VALIDE
    assert client.post(f"/declarations/{decl['id']}/decision", headers=dg, json={"decision": "APPROVE"}).status_code == 403
    r = client.post(f"/declarations/{decl['id']}/decision", headers=sa, json={"decision": "APPROVE", "comment": ""})
    assert r.json()["status"] == "APPROVED", r.text
    p = client.get(f"/projects/{pid}", headers=dg).json()
    assert next(m for m in p["milestones"] if m["id"] == mid)["status"] == "DONE"
    assert client.get("/dashboard/summary", headers=sa).json()["pending_approvals"] == 0
    token = tools.CURRENT_USER.set({"id": users[DG]["id"], "role": "ADMIN_DG"})
    try:
        out = json.loads(tools.project_status.invoke({"query": str(pid)}))
        jalon = next(j for j in out[0]["jalons"] if j["jalon"].startswith("Signature du contrat"))
        assert jalon["statut"] == "DONE" and jalon["label"] == "VALIDE"
        assert json.loads(tools.pending_declarations.invoke({})) == {"total": 0, "declarations": []}
    finally:
        tools.CURRENT_USER.reset(token)
    hist = [x["action"] for x in client.get(f"/declarations/{decl['id']}", headers=sa).json()["history"]]
    assert hist[0] == "declaration.submit" and "declaration.decision" in hist

    # 6. chat (scripted LLM): late tenders, art. 50, Tunisian, pending approvals
    def ask(message, *replies):
        fake = FakeLLM(replies)
        monkeypatch.setattr(graph, "_llm", lambda: fake)
        return asyncio.run(graph.run_chat(message, [], {"id": users[DG]["id"], "role": "ADMIN_DG"}))

    r = ask("Quels appels d'offres sont en retard ?", call("late_items", {}),
            AIMessage(content="L'AO 11/2026 et l'AO 12/2026 sont en retard (art. 8)."))
    assert r["success"] and "VALIDE" in r["labels"]
    r = ask("Un marché de travaux de 450 000 DT TTC peut-il passer en procédure simplifiée ?",
            call("threshold_check", {"nature": "TRAVAUX", "amount_ttc": 450000}),
            AIMessage(content="Oui : 450 000 DT TTC est dans la fourchette de l'art. 50 pour les travaux."))
    assert "art. 50" in r["message"] and "consolidée" in r["message"] and r["sources"]
    r = ask("Marché travaux b 450 000 dinars, ynajem ykoun procédure simplifiée ?",
            call("threshold_check", {"nature": "TRAVAUX", "amount_ttc": 450000}),
            AIMessage(content="Ey, 450 000 DT TTC fi west el fourchette mta3 l'art. 50."))
    assert r["lang"] in ("tn", "fr") and "art. 50" in r["message"]
    r = ask("Quelles déclarations attendent l'approbation ?", call("pending_declarations", {"only_waiting_approval": True}),
            AIMessage(content="Aucune déclaration n'attend l'approbation du Super Admin."))
    assert r["success"]

    # 7. Investisseur project with its own steps
    r = client.post("/projects", headers=dg, json={"type": "INVESTISSEUR", "title": "Acquisition lot 12 — ZI Bir El Kassaa",
                                                   "investor": "Société démo", "land_ref": "Lot 12", "commitments": "Démarrage sous 12 mois"})
    assert r.status_code == 201, r.text
    inv = r.json()
    for title, deadline in (("Signature du compromis de vente", "2026-12-20"), ("Dépôt du permis de bâtir", "2027-03-01")):
        assert client.post(f"/projects/{inv['id']}/milestones", headers=dg, json={"title": title, "deadline": deadline}).status_code == 201
    inv = client.get(f"/projects/{inv['id']}", headers=dg).json()
    assert inv["type"] == "INVESTISSEUR" and inv["company"] is None and len(inv["milestones"]) == 2
    assert client.post("/projects", headers=dg, json={"type": "INVESTISSEUR", "title": "Sans investisseur"}).status_code == 422

    # every write is audited
    actions = {a["action"] for a in client.get("/audit?page_size=200", headers=sa).json()["items"]}
    assert {"declaration.submit", "declaration.decision"} <= actions
