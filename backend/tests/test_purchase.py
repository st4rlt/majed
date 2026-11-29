"""Purchase guide ("je veux acheter 50 PC"): nature, TTC total computed by code, procedure at the art. 5 / 50
bounds, nothing guessed without an amount, fractionnement warning, chat wiring (scripted LLM)."""
import asyncio

import pytest
from langchain_core.messages import AIMessage

from agent import graph
from agent.guards import topic_guard
from app.db import new_session
from app.purchase import classify, purchase_guide
from app.thresholds import ThresholdNature as N


@pytest.mark.parametrize("need,nature", [
    ("i want to buy 50 pc", N.FOURNITURES_INFO), ("Je veux acheter 50 PC portables", N.FOURNITURES_INFO),
    ("nheb nechri 10 imprimantes", N.FOURNITURES_INFO), ("اقتناء حواسيب", N.FOURNITURES_INFO),
    ("achat de mobilier de bureau", N.FOURNITURES), ("travaux de clôture du siège", N.TRAVAUX),
    ("étude géotechnique", N.ETUDES), ("étude informatique du SI", N.ETUDES_INFO),
])
def test_classify(need, nature) -> None:
    assert classify(need)[0] == nature
    assert topic_guard(need) == "on"


def test_unknown_nature_is_not_guessed() -> None:
    assert classify("je veux 50 trucs") == (None, None)


def guide(**kw):
    with new_session() as db:
        return purchase_guide(db, kw.pop("need", "je veux acheter 50 PC"), **kw)


def test_no_amount_asks_instead_of_guessing(client) -> None:
    r = guide(quantity=50)
    assert "procedure" not in r and "montant_estime_ttc" not in r
    assert any("montant estimé TTC" in m for m in r["informations_manquantes"])
    assert r["seuils"]["procedure_simplifiee"] == {"min": 100000, "max": 200000}
    assert "art. 9" in r["fractionnement"] and r["label"] == "RECOMMANDATION_IA"
    assert len(r["procedures_possibles"]) == 3 and "art. 53" in r["procedures_possibles"][2]


def test_number_guard_reads_english_thousands() -> None:
    from agent.guards import number_guard
    assert number_guard("between 100,000 and 200,000 DT", ['{"min": 100000, "max": 200000}'], []) == []
    assert number_guard("about 150,000 DT", ['{"min": 100000}'], []) == ["150,000"]


@pytest.mark.parametrize("unit,procedure", [
    (1999.98, "CONSULTATION"),          # 99 999 DT < 100 000 (art. 5)
    (2000, "PROCEDURE_SIMPLIFIEE"),     # 100 000 DT: lower bound included (art. 50)
    (4000, "PROCEDURE_SIMPLIFIEE"),     # 200 000 DT: upper bound included
    (4000.02, "APPEL_D_OFFRES"),        # 200 001 DT
])
def test_procedure_at_bounds(client, unit, procedure) -> None:
    r = guide(quantity=50, unit_price_ttc=unit)
    assert r["procedure"] == procedure
    assert r["montant_estime_ttc"] == round(50 * unit, 3) and "calcul MAJED" in r["estimation"]


def test_steps_cite_articles(client) -> None:
    simple = guide(total_ttc=150000)
    assert "art. 51" in simple["commission"] and any("art. 8" in e for e in simple["etapes"])
    ao = guide(total_ttc=350000)
    assert any("art. 53" in e for e in ao["etapes"]) and "art. 41" in ao["conclusion"]
    works = guide(need="travaux d'aménagement", total_ttc=150000)
    assert works["procedure"] == "CONSULTATION"  # works: marché from 200 000 DT (art. 5)
    forced = guide(need="je veux 50 trucs", total_ttc=150000, nature="TRAVAUX")
    assert forced["nature"] == "TRAVAUX" and forced["nature_detectee_par"] == "indiquée par l'utilisateur"


class FakeLLM:
    def __init__(self, replies):
        self.replies = list(replies)

    def invoke(self, messages):
        return self.replies.pop(0)


def call(name, args):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": "c1", "type": "tool_call"}])


def test_chat_purchase_question(client, monkeypatch) -> None:
    fake = FakeLLM([call("purchase_guide", {"need": "i want to buy 50 pc", "quantity": 50, "unit_price_ttc": 2500}),
                    AIMessage(content="Recommandation IA : 50 × 2 500 DT = 125 000 DT TTC, procédure simplifiée "
                                      "(art. 50), commission d'achats spécifique (art. 51). Attention au "
                                      "fractionnement (art. 9).")])
    monkeypatch.setattr(graph, "_llm", lambda: fake)
    r = asyncio.run(graph.run_chat("i want to buy 50 pc at 2500 DT TTC each", [], {"id": None, "role": "ADMIN_DG"}))
    assert r["success"] and "RECOMMANDATION_IA" in r["labels"]
    assert any("art. 5, 9 et 50" in s["ref"] for s in r["sources"])
    assert "consolidated" in r["message"] and "125 000" in r["message"]  # number guard keeps the tool total

