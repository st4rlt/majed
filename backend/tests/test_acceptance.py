"""Team doc acceptance tests with no dedicated test elsewhere (the full 1-14 map is in PROGRESS.md, step 7).

#9  a T+5 alert is visible to the authorised users concerned (managers + the responsible agent).
#13 analysing a declaration with a missing document gives the sources and names the unknown / missing fields.
"""
from tests.test_deadlines import alerts, make_milestone, recompute
from tests.test_deadlines import on_day  # noqa: F401  (fixture)
from tests.test_workflow import AG, DG, SA, assign, h, submit
from tests.test_workflow import milestone, second_agent  # noqa: F401  (fixtures)


def test_9_t_plus_5_visible_to_authorised_users(client, users, on_day) -> None:  # noqa: F811
    on_day("2026-12-05")
    make_milestone(client, users)
    on_day("2026-12-16")
    recompute(client, users)
    for role in (SA, DG, AG):  # Super Admin, DG and the responsible agent
        late = client.get("/alerts?level=T_PLUS_5&page_size=50", headers=h(users, role)).json()["items"]
        assert late and late[0]["days_late"] == 6, role
        assert late[0]["responsible"]["id"] == users[AG]["id"] and late[0]["calculation"]
    assert any(a["level"] == "T_PLUS_5" for a in alerts(client, users))
    assert client.get("/alerts?level=T_PLUS_5").status_code == 401  # never without login


def test_13_missing_document_analysis_gives_sources_and_unknowns(client, users, second_agent, milestone,  # noqa: F811
                                                                  monkeypatch) -> None:
    from agent import analysis
    from app import routes_workflow

    class FakeLLM:
        def invoke(self, messages):
            class Msg:
                content = ('{"constat": "Réception annoncée sans PV joint", "preuves": ["description de la déclaration"],'
                           ' "references": ["CCAP art. 12"], "confiance": 0.5, "elements_manquants": '
                           '["PV de réception provisoire", "date de réception non justifiée"], '
                           '"recommandation": "Demander le PV"}')
            return Msg()

    monkeypatch.setattr(analysis, "get_llm", lambda: FakeLLM())
    monkeypatch.setattr(routes_workflow, "llm_ready", lambda: True)
    d = submit(client, h(users, AG), milestone, attachments=[])  # the PV is missing
    assign(client, users, d["id"], second_agent["id"])
    a2 = second_agent["headers"]
    client.post(f"/declarations/{d['id']}/start-review", headers=a2)
    a = client.post(f"/declarations/{d['id']}/ai-analysis", headers=a2).json()
    assert a["label"] == "RECOMMANDATION_IA"
    assert a["preuves"] and a["references"]  # sources of the finding
    assert "PV de réception provisoire" in a["elements_manquants"]  # unknown / missing fields named
    assert "Aucune pièce jointe à la déclaration" in a["elements_manquants"]  # plain-code check, not the LLM
    assert client.get(f"/declarations/{d['id']}", headers=a2).json()["status"] == "UNDER_REVIEW"  # AI decides nothing
