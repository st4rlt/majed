"""Step K: decree split by article, publication rules, legal search with citations."""
import csv
import importlib.util
from pathlib import Path

import pytest

from app.db import new_session
from app.enums import Role
from app.legal_import import DECREE_PDF, ONMP_DIR, load_decree, load_onmp, load_spec, pdf_text, split_articles
from app.models import AuditLog, LegalDoc

SA, AG = Role.SUPER_ADMIN, Role.AGENT_AFI
HAS_SEARCH = all(importlib.util.find_spec(m) for m in ("sentence_transformers", "rank_bm25", "numpy"))
QUESTIONS = Path(__file__).parent / "questions.csv"


@pytest.fixture(scope="module")
def articles():
    return split_articles(pdf_text(DECREE_PDF))


def test_all_194_articles_in_order(articles) -> None:
    assert [a.number for a in articles] == list(range(1, 195))
    art = {a.number: a.text.replace("’", "'") for a in articles}  # curly apostrophes in the PDF
    assert "deux cent mille (200.000) dinars à cinq cent mille" in art[50]
    assert "commission d'achats spécifique" in art[51]
    assert "vingt (20) jours" in art[72] and "Section" not in art[72][-40:]
    assert "trois jours ouvrables" in art[58]
    assert art[3].startswith("Les marchés publics sont des contrats écrits")  # head written "Art. 3. -"
    assert art[52].startswith("Les marchés sont passés suivant les étapes")  # head written without dash
    assert "examen professionnel" not in " ".join(art.values())  # other JORT items dropped


def test_import_is_draft_without_super_admin(client, users) -> None:
    with new_session() as db:
        res = load_decree(db, None, publish=False)
        assert res["articles"] == 194
        assert db.query(LegalDoc).filter(LegalDoc.publish_status == "PUBLISHED").count() == 0
        d = db.query(LegalDoc).filter(LegalDoc.article == "art. 72").one()
        assert d.rank.value == "REGLEMENTAIRE" and d.status.value == "NON_CONFIRME"
        assert "2018-416 non intégrées" in d.version and d.file.endswith("#page=670")
    assert client.get("/kb/articles/72", headers=users[SA]["headers"]).status_code == 404  # drafts never cited
    assert client.get("/kb/articles/72", headers=users[AG]["headers"]).status_code == 403  # legal base: Super Admin page


def test_publish_by_super_admin_and_idempotent(client, users) -> None:
    with new_session() as db:
        load_decree(db, users[SA]["id"], publish=True)
        again = load_decree(db, users[SA]["id"], publish=True)
        assert again == {"articles": 194, "created": 0, "updated": 0}
        spec = load_spec(db, users[SA]["id"], publish=True)
        assert spec["sections"] == 15
        s = db.query(LegalDoc).filter(LegalDoc.article == "§ VI").one()
        assert s.rank.value == "INTERNE_AFI" and "non réglementaire" in s.version
        assert db.query(AuditLog).filter(AuditLog.action == "kb.import_decree").count() == 2
    r = client.get("/kb/articles/50", headers=users[SA]["headers"]).json()
    assert r["citation"].startswith("Décret 2014-1039, art. 50 — texte initial")
    assert "500 000" in r["text"] or "500.000" in r["text"]


@pytest.mark.skipif(not HAS_SEARCH, reason="search libraries not installed")
def test_search_eval(client, users) -> None:
    from app import legal_search
    with new_session() as db:
        load_decree(db, users[SA]["id"], publish=True)
        load_spec(db, users[SA]["id"], publish=True)
        if ONMP_DIR.is_dir():
            load_onmp(db, users[SA]["id"], publish=True)
        assert legal_search.build_index(db) > 194
    rows = list(csv.DictReader(QUESTIONS.open(encoding="utf-8")))
    misses = []
    for q in rows:
        if q["expected"].startswith("file:") and not ONMP_DIR.is_dir():
            continue
        hits = legal_search.search_legal(q["search_query"], k=3)
        got = [h["article"] or Path((h["file"] or "").split("#")[0]).name for h in hits]
        want = q["expected"].removeprefix("file:")
        if want not in got:
            misses.append((q["id"], want, got))
    assert not misses, misses
    top3 = legal_search.search_legal("délai avis commission de contrôle des marchés", k=3)
    hit = next(h for h in top3 if h["article"] == "art. 72")
    assert "2014-1039" in hit["citation"] and hit["rank"] == "REGLEMENTAIRE"
    # the route
    r = client.get("/kb/search?q=commission d'achats procédure simplifiée", headers=users[SA]["headers"]).json()
    assert r["items"][0]["article"] == "art. 51"
    # a question with nothing relevant returns nothing rather than a random article
    assert legal_search.search_legal("recette du couscous au poisson", k=3) == []


@pytest.mark.skipif(not ONMP_DIR.is_dir(), reason="data/ONMP not present")
def test_onmp_guides(client, users) -> None:
    with new_session() as db:
        res = load_onmp(db, None, publish=False)
        loaded = {x["file"] for x in res["loaded"]}
        skipped = {x["file"]: x for x in res["skipped"]}
        assert "guide-général-des-marchés-publics.pdf" in loaded and len(loaded) == 6
        # fonts without usable text are flagged, never imported as garbage
        assert set(skipped) == {"Guide_de_fournitures_arabe.pdf",
                                "guide-de-management-des-risques-dans-les-marchés-publics.pdf"}
        assert all("OCR" in x["reason"] for x in skipped.values())
        g = db.query(LegalDoc).filter(LegalDoc.ref == "ONMP — guide-général-des-marchés-publics.pdf").one()
        assert g.rank.value == "DOCTRINE_ONMP" and g.publish_status.value == "DRAFT"
        assert "non réglementaire" in g.version and "juin 2016" in g.version
        assert "الصفقات العمومية" in g.text and "ﺋ" not in g.text  # presentation forms normalised
        assert "\f" in g.text  # pages kept for citations
        oecd = db.query(LegalDoc).filter(LegalDoc.title.like("OCDE%")).one()
        assert "opinions de l'OCDE" in oecd.version
