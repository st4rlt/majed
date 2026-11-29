"""Step 5: chat graph with a scripted fake LLM (no network), guards, labels, citations, role scoping, SSE route."""
import asyncio
import json

import pytest
from langchain_core.messages import AIMessage

from agent import graph
from app.config import REPO_ROOT
from app.enums import Role

SA, DG, AG = Role.SUPER_ADMIN, Role.ADMIN_DG, Role.AGENT_AFI
XLSX = REPO_ROOT / "docs" / "as .xlsx"


class FakeLLM:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), []

    def invoke(self, messages):
        self.calls.append(messages)
        return self.replies.pop(0)


def call(name, args, i="c1"):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": i, "type": "tool_call"}])


@pytest.fixture()
def llm(monkeypatch):
    holder = {}

    def use(*replies):
        holder["llm"] = FakeLLM(replies)
        monkeypatch.setattr(graph, "_llm", lambda: holder["llm"])
        return holder["llm"]
    return use


@pytest.fixture()
def imported(client, users):
    with open(XLSX, "rb") as f:
        assert client.post("/kb/import-excel", headers=users[SA]["headers"],
                           files={"file": ("as .xlsx", f)}).status_code == 200


def ask(message, role="ADMIN_DG", uid=None, history=None):
    return asyncio.run(graph.run_chat(message, history or [], {"id": uid, "role": role}))


def test_off_topic_refused_without_llm(llm) -> None:
    fake = llm()
    r = ask("Qui va gagner le match de football ce soir ?")
    assert "MAJED" in r["message"] and fake.calls == []


def test_tender_answer_from_tool_is_labelled(llm, imported) -> None:
    fake = llm(call("tender_status", {"ref": "AO 11/2026"}),
               AIMessage(content="L'AO 11/2026 est en évaluation depuis le 2026-08-19 (donnée validée)."))
    r = ask("Où en est l'appel d'offres 11/2026 ?")
    assert r["success"] and "11/2026" in r["message"]
    assert r["labels"] == ["VALIDE"] and r["sources"][0]["title"] == "Tableau de suivi AFI"
    tool_out = fake.calls[1][-1].content
    assert '"etape": "en évaluation"' in tool_out and "EVALUATION_REF_60" not in tool_out


def test_number_guard_retries_then_falls_back(llm, imported) -> None:
    llm(call("tender_status", {"ref": "11/2026"}),
        AIMessage(content="L'AO 11/2026 a 4321 jours de retard."),
        AIMessage(content="Toujours 4321 jours de retard."))
    r = ask("Retard de l'AO 11/2026 ?")
    assert r["success"] is False and "4321" not in r["message"]


def test_number_guard_accepts_corrected_answer(llm, imported) -> None:
    llm(call("tender_status", {"ref": "11/2026"}),
        AIMessage(content="L'AO 11/2026 a 4321 jours de retard."),
        AIMessage(content="L'AO 11/2026 est en évaluation."))
    r = ask("Retard de l'AO 11/2026 ?")
    assert r["success"] and r["message"].startswith("L'AO 11/2026 est en évaluation")


def test_legal_answer_gets_citation_and_version_warning(llm, monkeypatch) -> None:
    from app import legal_search
    hit = {"doc_id": 1, "page": None, "citation": "Décret 2014-1039, art. 50 — texte initial, JORT n° 22 du 18/03/2014",
           "rank": "REGLEMENTAIRE", "status": "NON_CONFIRME", "text": "De deux cent mille (200.000) dinars à cinq cent mille (500 000) dinars pour les travaux."}
    monkeypatch.setattr(legal_search, "search_legal", lambda q, k=5: [hit])
    llm(call("search_legal", {"question_in_french": "seuils procédure simplifiée travaux"}),
        AIMessage(content="Pour les travaux, la procédure simplifiée s'applique de 200.000 à 500 000 dinars."))
    r = ask("seuil procédure simplifiée travaux ?")
    assert "Source : Décret 2014-1039, art. 50" in r["message"]
    assert "version consolidée" in r["message"]
    assert r["sources"][0]["ref"].startswith("Décret 2014-1039, art. 50")


def test_threshold_tool_is_plain_code(llm) -> None:
    fake = llm(call("threshold_check", {"nature": "TRAVAUX", "amount_ttc": 450000}),
               AIMessage(content="450 000 DT TTC de travaux : éligible à la procédure simplifiée (art. 50), "
                                 "à vérifier sur la version consolidée."))
    r = ask("Un marché de travaux de 450 000 DT TTC peut-il passer en procédure simplifiée ?")
    out = json.loads(fake.calls[1][-1].content)
    assert out["eligible"] is True and out["range"] == {"min": 200000, "max": 500000}
    assert r["success"] and "art. 50" in r["message"]


def test_recommendation_label(llm) -> None:
    llm(AIMessage(content="Recommandation IA : relancer la commission d'évaluation cette semaine."))
    r = ask("Que faire pour le retard d'évaluation ?")
    assert "RECOMMANDATION_IA" in r["labels"]


def test_llm_down_gives_fallback(monkeypatch) -> None:
    class Down:
        def invoke(self, _):
            raise RuntimeError("401 no credit")
    monkeypatch.setattr(graph, "_llm", lambda: Down())
    r = ask("Quels appels d'offres sont en retard ?")
    assert r["success"] is False and "401" not in r["message"]


def test_agent_sees_only_own_declarations(client, users, llm) -> None:
    hd = users[DG]["headers"]
    pid = client.post("/projects", headers=hd, json={"type": "INVESTISSEUR", "title": "Acquisition lot 3",
                                                     "investor": "Inv"}).json()["id"]
    mid = client.post(f"/projects/{pid}/milestones", headers=hd,
                      json={"title": "Permis", "deadline": "2026-12-20"}).json()["id"]
    client.post("/declarations", headers=users[SA]["headers"], json={"milestone_id": mid,
                                                                     "description": "Permis déposé le 20/11"})
    fake = llm(call("pending_declarations", {}), AIMessage(content="Aucune déclaration en attente pour vous."))
    ask("Quelles déclarations attendent ?", role="AGENT_AFI", uid=users[AG]["id"])
    assert json.loads(fake.calls[1][-1].content) == {"total": 0, "declarations": []}
    fake = llm(call("pending_declarations", {}), AIMessage(content="Une déclaration est déclarée, non validée."))
    r = ask("Quelles déclarations attendent ?", role="ADMIN_DG", uid=users[DG]["id"])
    assert '"label": "DECLARE_NON_VALIDE"' in fake.calls[1][-1].content and r["labels"] == ["DECLARE_NON_VALIDE"]


def test_chat_route_streams_and_logs(client, users, llm) -> None:
    assert client.post("/chat", json={"message": "bonjour"}).status_code == 401
    llm(AIMessage(content="Bonjour, je suis MAJED. Posez votre question sur les marchés publics."))
    with client.stream("POST", "/chat", headers=users[AG]["headers"],
                       json={"message": "Bonjour, aide sur les appels d'offres"}) as r:
        body = "".join(r.iter_text())
    events = [line[len("event: "):].strip() for line in body.splitlines() if line.startswith("event: ")]
    assert events[0] == "token" and events[-1] == "final"
    final = json.loads([ln for ln in body.splitlines() if ln.startswith("data: ")][-1][len("data: "):])
    assert final["message"].startswith("Bonjour") and final["log_id"] and final["lang"] == "fr"
    from app.db import new_session
    from app.models import ChatLog
    with new_session() as db:
        assert db.get(ChatLog, final["log_id"]).user_id == users[AG]["id"]


def test_parallel_tool_calls_share_db_safely(llm, imported) -> None:
    both = AIMessage(content="", tool_calls=[
        {"name": "late_items", "args": {}, "id": "a", "type": "tool_call"},
        {"name": "list_tenders", "args": {}, "id": "b", "type": "tool_call"},
        {"name": "portfolio_summary", "args": {}, "id": "c", "type": "tool_call"}])
    fake = llm(both, AIMessage(content="Deux appels d'offres sont en retard."))
    ask("Quels appels d'offres sont en retard ?")
    outs = [m.content for m in fake.calls[1] if m.type == "tool"]
    assert len(outs) == 3 and not any(o.startswith("ERREUR_DONNEES") for o in outs)


def test_citations_kept_when_legal_result_is_cut() -> None:
    """A long search_legal result is cut by _dump ("…(tronqué)"): its citations must still become sources."""
    from langchain_core.messages import ToolMessage
    hits = [{"citation": f"Décret 2014-1039, art. {n} — texte initial", "rang": "REGLEMENTAIRE", "statut": "NON_CONFIRME",
             "texte": "x" * 700} for n in (51, 50, 5, 9, 53)]
    content = json.dumps(hits, ensure_ascii=False)[:2000] + "…(tronqué)"
    labels, sources, citations, decree = graph.collect([ToolMessage(content=content, name="search_legal", tool_call_id="c1")])
    assert citations[0] == "Décret 2014-1039, art. 51 — texte initial" and len(sources) >= 2 and decree
