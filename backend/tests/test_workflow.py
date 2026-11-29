"""Step 3: tasks + declaration state machine (acceptance 4-7)."""
import pytest

from app.db import new_session
from app.enums import AlertLevel, Role
from app.models import Alert, User
from app.auth import hash_password, make_token

SA, DG, AG = Role.SUPER_ADMIN, Role.ADMIN_DG, Role.AGENT_AFI


def h(users, role):
    return users[role]["headers"]


@pytest.fixture()
def second_agent(users) -> dict:
    with new_session() as db:
        u = User(email="agent2@test.tn", name="Agent Deux", role=AG, password_hash=hash_password("x-password-1"))
        db.add(u)
        db.commit()
        return {"id": u.id, "headers": {"Authorization": f"Bearer {make_token(u.id)}"}}


@pytest.fixture()
def milestone(client, users) -> int:
    hd = h(users, DG)
    pid = client.post("/projects", headers=hd, json={"type": "ENTREPRENEUR", "title": "Travaux voirie zone X",
                                                     "company": "Entreprise Y"}).json()["id"]
    return client.post(f"/projects/{pid}/milestones", headers=hd,
                       json={"title": "Procès-verbal de réception provisoire", "deadline": "2026-12-10"}).json()["id"]


def submit(client, headers, mid, attachments=None) -> dict:
    r = client.post("/declarations", headers=headers, json={
        "milestone_id": mid, "description": "Réception provisoire effectuée le 25/11/2026, PV joint.",
        "attachments": attachments if attachments is not None else [{"name": "PV réception", "ref": "PV-2026-11"}]})
    assert r.status_code == 201, r.text
    return r.json()


def assign(client, users, decl_id, agent_id) -> dict:
    r = client.post("/tasks", headers=h(users, DG), json={"entity_type": "declaration", "entity_id": decl_id,
                                                          "assigned_to": agent_id, "priority": "HIGH",
                                                          "due_date": "2026-12-05"})
    assert r.status_code == 201, r.text
    return r.json()


def milestone_status(client, users, mid) -> str:
    pid = client.get("/declarations", headers=h(users, SA)).json()["items"][0]["project_id"]
    p = client.get(f"/projects/{pid}", headers=h(users, SA)).json()
    return next(m["status"] for m in p["milestones"] if m["id"] == mid)


def test_full_happy_path(client, users, second_agent, milestone) -> None:
    d = submit(client, h(users, AG), milestone)
    assert d["status"] == "SUBMITTED"
    assert milestone_status(client, users, milestone) == "OPEN"  # submitting never closes a milestone
    task = assign(client, users, d["id"], second_agent["id"])
    assert task["title"].startswith("Vérifier la déclaration")
    a2 = second_agent["headers"]
    assert client.post(f"/declarations/{d['id']}/start-review", headers=a2).json()["status"] == "UNDER_REVIEW"
    r = client.post(f"/declarations/{d['id']}/report", headers=a2,
                    json={"verdict": "VERIFIED", "observations": "PV conforme, signé par les deux parties."})
    assert r.json()["status"] == "VERIFIED"
    assert milestone_status(client, users, milestone) == "OPEN"  # verified is not enough
    assert client.post(f"/declarations/{d['id']}/send", headers=a2).json()["status"] == \
        "PENDING_SUPER_ADMIN_APPROVAL"
    r = client.post(f"/declarations/{d['id']}/decision", headers=h(users, SA), json={"decision": "APPROVE"})
    body = r.json()
    assert body["status"] == "APPROVED" and body["milestone"]["status"] == "DONE"
    assert client.post(f"/declarations/{d['id']}/publish", headers=h(users, SA)).json()["status"] == "PUBLISHED"
    actions = [x["action"] for x in client.get(f"/declarations/{d['id']}", headers=h(users, SA)).json()["history"]]
    assert actions == ["declaration.submit", "declaration.assign", "declaration.start_review",
                       "declaration.report", "declaration.send", "declaration.decision", "declaration.publish"]


def test_illegal_moves_are_409(client, users, second_agent, milestone) -> None:
    d = submit(client, h(users, AG), milestone)
    assign(client, users, d["id"], second_agent["id"])
    a2 = second_agent["headers"]
    assert client.post(f"/declarations/{d['id']}/send", headers=a2).status_code == 409
    assert client.post(f"/declarations/{d['id']}/report", headers=a2,
                       json={"verdict": "VERIFIED", "observations": "trop tôt"}).status_code == 409
    assert client.post(f"/declarations/{d['id']}/decision", headers=h(users, SA),
                       json={"decision": "APPROVE"}).status_code == 409
    assert client.post(f"/declarations/{d['id']}/publish", headers=h(users, SA)).status_code == 409
    # second declaration on the same milestone while the first is running
    r = client.post("/declarations", headers=h(users, AG), json={"milestone_id": milestone,
                                                                 "description": "Doublon de déclaration"})
    assert r.status_code == 409


def test_roles_and_assignment(client, users, second_agent, milestone) -> None:
    d = submit(client, h(users, AG), milestone)
    # DG cannot submit, agent cannot assign, the submitter cannot verify their own declaration
    assert client.post("/declarations", headers=h(users, DG), json={"milestone_id": milestone,
                                                                    "description": "Test DG"}).status_code == 403
    assert client.post("/tasks", headers=h(users, AG), json={"entity_type": "declaration", "entity_id": d["id"],
                                                             "assigned_to": users[AG]["id"]}).status_code == 403
    r = client.post("/tasks", headers=h(users, DG), json={"entity_type": "declaration", "entity_id": d["id"],
                                                          "assigned_to": users[AG]["id"]})
    assert r.status_code == 422
    # a task can only go to an agent
    r = client.post("/tasks", headers=h(users, DG), json={"entity_type": "declaration", "entity_id": d["id"],
                                                          "assigned_to": users[SA]["id"]})
    assert r.status_code == 422
    assign(client, users, d["id"], second_agent["id"])
    # the submitter is not the assigned agent: cannot start the review
    assert client.post(f"/declarations/{d['id']}/start-review", headers=h(users, AG)).status_code == 403
    # agent sees only their declarations and tasks
    assert client.get("/tasks", headers=h(users, AG)).json()["total"] == 0
    assert client.get("/tasks", headers=second_agent["headers"]).json()["total"] == 1
    assert client.get("/tasks", headers=h(users, DG)).json()["total"] == 1


def test_agent_cannot_see_others_declarations(client, users, second_agent, milestone) -> None:
    d = submit(client, h(users, SA), milestone)
    assert client.get("/declarations", headers=second_agent["headers"]).json()["total"] == 0
    assert client.get(f"/declarations/{d['id']}", headers=second_agent["headers"]).status_code == 404
    assign(client, users, d["id"], second_agent["id"])
    assert client.get(f"/declarations/{d['id']}", headers=second_agent["headers"]).status_code == 200


def test_more_info_loop_and_reject_needs_reason(client, users, second_agent, milestone) -> None:
    d = submit(client, h(users, AG), milestone, attachments=[])
    assign(client, users, d["id"], second_agent["id"])
    a2 = second_agent["headers"]
    client.post(f"/declarations/{d['id']}/start-review", headers=a2)
    r = client.post(f"/declarations/{d['id']}/report", headers=a2,
                    json={"verdict": "NEEDS_MORE_INFORMATION", "observations": "PV manquant.",
                          "missing": ["PV de réception signé"]})
    assert r.json()["status"] == "NEEDS_MORE_INFORMATION"
    # only the submitter completes
    assert client.post(f"/declarations/{d['id']}/complement", headers=a2,
                       json={"description": "PV ajouté"}).status_code == 403
    r = client.post(f"/declarations/{d['id']}/complement", headers=h(users, AG),
                    json={"description": "PV signé ajouté", "attachments": [{"name": "PV signé"}]})
    assert r.json()["status"] == "SUBMITTED" and len(r.json()["attachments"]) == 1
    client.post(f"/declarations/{d['id']}/start-review", headers=a2)
    client.post(f"/declarations/{d['id']}/report", headers=a2,
                json={"verdict": "VERIFIED", "observations": "Complément conforme."})
    client.post(f"/declarations/{d['id']}/send", headers=a2)
    assert client.post(f"/declarations/{d['id']}/decision", headers=h(users, SA),
                       json={"decision": "REJECT"}).status_code == 422  # reason required
    r = client.post(f"/declarations/{d['id']}/decision", headers=h(users, SA),
                    json={"decision": "MORE_INFO", "comment": "Joindre l'attestation de l'entreprise"})
    assert r.json()["status"] == "NEEDS_MORE_INFORMATION"
    assert milestone_status(client, users, milestone) == "OPEN"


def test_super_admin_cannot_approve_own_declaration(client, users, second_agent, milestone) -> None:
    d = submit(client, h(users, SA), milestone)
    assign(client, users, d["id"], second_agent["id"])
    a2 = second_agent["headers"]
    client.post(f"/declarations/{d['id']}/start-review", headers=a2)
    client.post(f"/declarations/{d['id']}/report", headers=a2, json={"verdict": "VERIFIED", "observations": "OK ok"})
    client.post(f"/declarations/{d['id']}/send", headers=a2)
    r = client.post(f"/declarations/{d['id']}/decision", headers=h(users, SA), json={"decision": "APPROVE"})
    assert r.status_code == 409


def test_approval_closes_open_alerts(client, users, second_agent, milestone) -> None:
    with new_session() as db:
        from datetime import date
        db.add(Alert(milestone_id=milestone, level=AlertLevel.T_MINUS_5, deadline=date(2026, 12, 10),
                     calculation="test"))
        db.commit()
    d = submit(client, h(users, AG), milestone)
    assign(client, users, d["id"], second_agent["id"])
    a2 = second_agent["headers"]
    client.post(f"/declarations/{d['id']}/start-review", headers=a2)
    client.post(f"/declarations/{d['id']}/report", headers=a2, json={"verdict": "VERIFIED", "observations": "OK ok"})
    client.post(f"/declarations/{d['id']}/send", headers=a2)
    client.post(f"/declarations/{d['id']}/decision", headers=h(users, SA), json={"decision": "APPROVE"})
    with new_session() as db:
        assert db.query(Alert).one().status.value == "CLOSED"


def test_ai_analysis_is_a_draft(client, users, second_agent, milestone, monkeypatch) -> None:
    from agent import analysis
    from app import routes_workflow
    seen = {}

    class FakeLLM:
        def invoke(self, messages):
            seen["prompt"] = messages[1].content

            class Msg:
                content = ('Voici : {"constat": "PV présent", "preuves": ["PV-2026-11"], "references": [], '
                           '"confiance": 1.7, "elements_manquants": [], "recommandation": "Conforme"}')
            return Msg()

    monkeypatch.setattr(analysis, "get_llm", lambda: FakeLLM())
    monkeypatch.setattr(routes_workflow, "llm_ready", lambda: True)
    d = submit(client, h(users, AG), milestone)
    assign(client, users, d["id"], second_agent["id"])
    a2 = second_agent["headers"]
    assert client.post(f"/declarations/{d['id']}/ai-analysis", headers=a2).status_code == 409  # not under review
    client.post(f"/declarations/{d['id']}/start-review", headers=a2)
    r = client.post(f"/declarations/{d['id']}/ai-analysis", headers=a2)
    a = r.json()
    assert r.status_code == 201 and a["label"] == "RECOMMANDATION_IA" and a["confiance"] == 0.7
    assert a["recommandation"].startswith("Recommandation IA")
    assert "<declaration>" in seen["prompt"] and "PV réception" in seen["prompt"]
    detail = client.get(f"/declarations/{d['id']}", headers=a2).json()
    assert detail["status"] == "UNDER_REVIEW" and len(detail["ai_analyses"]) == 1  # AI moved nothing


def test_ai_failure_is_clean(client, users, second_agent, milestone, monkeypatch) -> None:
    from agent import analysis
    from app import routes_workflow

    class Broken:
        def invoke(self, _):
            raise RuntimeError("upstream 500 secret detail")

    monkeypatch.setattr(analysis, "get_llm", lambda: Broken())
    monkeypatch.setattr(routes_workflow, "llm_ready", lambda: True)
    d = submit(client, h(users, AG), milestone)
    assign(client, users, d["id"], second_agent["id"])
    client.post(f"/declarations/{d['id']}/start-review", headers=second_agent["headers"])
    r = client.post(f"/declarations/{d['id']}/ai-analysis", headers=second_agent["headers"])
    assert r.status_code == 503 and "secret" not in r.text


def test_task_update_by_owner_only(client, users, second_agent, milestone) -> None:
    d = submit(client, h(users, AG), milestone)
    t = assign(client, users, d["id"], second_agent["id"])
    assert client.patch(f"/tasks/{t['id']}", headers=h(users, AG), json={"status": "DONE"}).status_code == 403
    r = client.patch(f"/tasks/{t['id']}", headers=second_agent["headers"],
                     json={"status": "IN_PROGRESS", "result": "Vérification en cours"})
    assert r.json()["status"] == "IN_PROGRESS"
