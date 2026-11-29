"""Purchase guide: "je veux acheter 50 PC" -> nature, estimated TTC total, procedure, commission, steps, risks.
Plain code (spec § V phases 1-3, BF04, BF05), never the LLM. Every rule quoted below was checked against the
decree 2014-1039 text in the knowledge base (texte initial, JORT n° 22 du 18/03/2014):

  art. 5   marché public required from 200 000 DT (travaux), 100 000 DT (études and supplies in IT / telecom),
           100 000 DT (supplies in other sectors), 50 000 DT (études); below: "mise en concurrence par voie de
           consultation ... à travers des procédures écrites"
  art. 8   annual plan of procurement; published at least 30 days before any procedure starts
  art. 9   splitting orders to avoid a written contract or the control commission is forbidden
  art. 16  allotment (lots) when it helps national firms or brings technical / financial / social advantages
  art. 29  the tender documents (cahiers des charges)
  art. 41  contracts are awarded after competition by call for tenders (appel d'offres)
  art. 50  simplified procedure ranges (app.thresholds)
  art. 51  simplified procedure: press + public procurement website, "délai raisonnable" set by the buyer,
           commission d'achats spécifique (opening + evaluation)
  art. 52  steps: call for competition, opening, evaluation, award, publication of the award
  art. 53  call for tenders notice: at least 30 days before the deadline for offers (15 days if urgent)

The AI never estimates a price: amounts come from the user. Without an amount, the guide says what is missing.
"""
import re
import unicodedata
from typing import Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Tender
from app.rules import DECREE
from app.thresholds import RANGES, WARNING, ThresholdNature, fmt, threshold_check

# keyword groups -> nature. Words are matched on the normalised need (lower case, no accents).
# "plan_words" are searched in the objects of the AFI plan (Arabic) to flag lines already planned (art. 9).
_KEYWORDS: list[tuple[ThresholdNature, list[str], list[str]]] = [
    (ThresholdNature.ETUDES_INFO,
     [r"etudes? (?:informatique|du systeme d.information|si)\b", r"schema directeur informatique",
      r"developpement (?:d.une |d.un )?(?:application|logiciel|site)", r"دراس\w* (?:إعلامي|اعلامي)\w*"],
     ["إعلامي", "اعلامي", "منظومة"]),
    (ThresholdNature.FOURNITURES_INFO,
     [r"\bpcs?\b", r"ordinateurs?", r"laptops?", r"portables?", r"imprimantes?", r"serveurs?", r"scanners?",
      r"logiciels?", r"licences?", r"tablettes?", r"ecrans?", r"onduleurs?", r"switch", r"routeurs?",
      r"informatiques?", r"computers?", r"printers?", r"\bservers?\b", r"software",
      r"حاسوب\w*", r"حواسيب", r"كمبيوتر\w*", r"طابع\w*", r"خادم\w*", r"إعلامي\w*", r"اعلامي\w*",
      r"\bpc\b", r"\bord(?:i|y)\b"],
     ["إعلامي", "اعلامي", "حواسيب", "حاسوب"]),
    (ThresholdNature.TRAVAUX,
     [r"travaux", r"construction", r"construire", r"amenagement", r"rehabilitation", r"voirie", r"batiment",
      r"assainissement", r"cloture", r"works?", r"أشغال", r"اشغال", r"تهيئة", r"بناء", r"تعبيد", r"تطهير"],
     ["أشغال", "اشغال", "تهيئة"]),
    (ThresholdNature.ETUDES,
     [r"etudes?", r"conception", r"assistance technique", r"expertise", r"study", r"دراس\w*"],
     ["دراس"]),
    (ThresholdNature.FOURNITURES,
     [r"fournitures?", r"mobilier", r"bureaux?", r"chaises?", r"vehicules?", r"voitures?", r"papier",
      r"consommables?", r"climatiseurs?", r"nettoyage", r"gardiennage", r"furniture", r"cars?",
      r"اقتناء", r"معدات", r"أثاث", r"اثاث", r"سيار\w*", r"ورق\w*", r"مكتب\w*", r"تنظيف", r"حراسة"],
     ["اقتناء", "معدات", "أثاث", "مكتبية"]),
]

SPLIT_WARNING = ("Interdiction du fractionnement (art. 9) : la valeur à retenir est celle du besoin total de "
                 "l'année pour des prestations de même nature, pas celle d'une commande isolée.")


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def classify(need: str) -> tuple[Optional[ThresholdNature], Optional[str]]:
    """-> (nature, word that matched) from the wording of the need; (None, None) if unclear."""
    text = _norm(need)
    for nature, patterns, _ in _KEYWORDS:
        for p in patterns:
            m = re.search(p, text)
            if m:
                return nature, m.group(0)
    return None, None


def _plan_lines(db: Session, nature: ThresholdNature, year: Optional[int]) -> list[dict]:
    words = next(w for n, _, w in _KEYWORDS if n == nature)
    stmt = select(Tender).where(or_(*[Tender.object.ilike(f"%{w}%") for w in words]))
    if year:
        stmt = stmt.where(or_(Tender.ref.ilike(f"%/{year}"), Tender.ref.is_(None)))
    return [{"ao": t.ref or f"plan n° {t.plan_no}", "objet": t.object[:160], "etape": t.stage.value,
             "label": "VALIDE"} for t in db.scalars(stmt.order_by(Tender.id)).all()[:5]]


def purchase_guide(db: Session, need: str, quantity: Optional[float] = None, unit_price_ttc: Optional[float] = None,
                   total_ttc: Optional[float] = None, nature: Optional[str] = None,
                   year: Optional[int] = None, with_plan: bool = True) -> dict:
    """Guide for a purchase need. Amounts are the user's own estimates (TTC); nothing is guessed."""
    found, word = classify(need)
    chosen = ThresholdNature(nature) if nature in ThresholdNature.__members__ else found
    out: dict = {"besoin": need[:300], "label": "RECOMMANDATION_IA", "version": DECREE,
                 "source": "Décret 2014-1039 (texte initial) — calcul fait par le code MAJED, pas par l'IA",
                 "avertissement": WARNING}
    missing: list[str] = []

    if chosen is None:
        missing.append("nature de la commande (travaux, fournitures informatiques, autres fournitures ou services, "
                       "études informatiques, autres études)")
    else:
        lo, hi, label = RANGES[chosen]
        out["nature"] = chosen.value
        out["nature_label"] = label
        out["nature_detectee_par"] = (f"le mot « {word} » du besoin (à confirmer par l'utilisateur)"
                                      if found == chosen and word else "indiquée par l'utilisateur")
        out["seuils"] = {"marche_public_obligatoire_a_partir_de": lo, "procedure_simplifiee": {"min": lo, "max": hi},
                         "appel_offres_au_dessus_de": hi, "articles": "art. 5 et art. 50"}

    # estimated TTC value: given total, or quantity x unit price (computed here, never by the LLM)
    amount = None
    if total_ttc is not None and total_ttc > 0:
        amount = float(total_ttc)
        out["estimation"] = f"{fmt(amount)} TTC (montant indiqué par l'utilisateur)"
    elif quantity and unit_price_ttc and quantity > 0 and unit_price_ttc > 0:
        amount = round(float(quantity) * float(unit_price_ttc), 3)
        q = int(quantity) if float(quantity).is_integer() else quantity
        out["estimation"] = f"{q} × {fmt(unit_price_ttc)} TTC = {fmt(amount)} TTC (calcul MAJED)"
    else:
        missing.append("montant estimé TTC du besoin total (ou prix unitaire estimé TTC et quantité) — MAJED ne "
                       "devine jamais un prix : estimation à demander à la direction technique ou par prospection")
    if quantity:
        out["quantite"] = quantity
    if amount is not None:
        out["montant_estime_ttc"] = amount

    if missing:
        out["informations_manquantes"] = missing
        if chosen is not None:
            lo, hi, _ = RANGES[chosen]
            out["procedures_possibles"] = [
                f"moins de {fmt(lo)} TTC : consultation écrite, pas de marché public obligatoire (art. 5)",
                f"de {fmt(lo)} à {fmt(hi)} TTC : procédure simplifiée, commission d'achats spécifique (art. 50, 51)",
                f"plus de {fmt(hi)} TTC : appel d'offres (art. 41, 42), avis publié au moins 30 jours avant la date "
                "limite des offres (art. 53)"]
        out["conclusion"] = ("Impossible de conclure sur la procédure sans ces informations (spec : jamais sur le seul "
                             "intitulé du besoin).")
    else:
        assert chosen is not None and amount is not None
        check = threshold_check(chosen, amount)
        lo, hi, _ = RANGES[chosen]
        common_end = ["Ouverture des offres, évaluation, attribution, publication de l'attribution (art. 52)."]
        if check["position"] == "SOUS_SEUIL":
            out["procedure"] = "CONSULTATION"
            out["conclusion"] = (f"{fmt(amount)} TTC < {fmt(lo)} : pas de marché public obligatoire ; mise en "
                                 "concurrence par voie de consultation, selon des procédures écrites (art. 5).")
            out["commission"] = "Selon la procédure écrite interne de consultation de l'AFI (art. 5) — à confirmer."
            out["etapes"] = ["Définir le besoin et l'estimer (TTC) sur l'année (art. 9).",
                             "Consulter plusieurs fournisseurs par écrit (art. 5).",
                             "Comparer les offres et retenir la mieux-disante selon la procédure écrite AFI."]
        elif check["position"] == "DANS_LA_FOURCHETTE":
            out["procedure"] = "PROCEDURE_SIMPLIFIEE"
            out["conclusion"] = (f"{fmt(amount)} TTC entre {fmt(lo)} et {fmt(hi)} : marché passable selon la "
                                 "procédure simplifiée (art. 50).")
            out["commission"] = check["commission"]
            out["etapes"] = ["Inscrire le marché au plan prévisionnel annuel, publié au moins 30 jours avant le "
                             "lancement (art. 8).",
                             "Préparer les documents de mise en concurrence (cahier des charges, art. 29 ; "
                             "allotissement si utile, art. 16).",
                             "Publier l'appel à la concurrence par voie de presse et sur le site des marchés publics, "
                             "avec un délai raisonnable fixé par l'acheteur public (art. 51).",
                             "Ouverture et évaluation par la commission d'achats spécifique (art. 51)."] + common_end
        else:
            out["procedure"] = "APPEL_D_OFFRES"
            out["conclusion"] = (f"{fmt(amount)} TTC > {fmt(hi)} : au-dessus de la procédure simplifiée ; marché "
                                 "par appel d'offres (art. 41, art. 42).")
            out["commission"] = (check["commission"] + " Avis de la commission de contrôle des marchés compétente "
                                 "(compétence selon les seuils, non paramétrée dans MAJED).")
            out["etapes"] = ["Inscrire le marché au plan prévisionnel annuel, publié au moins 30 jours avant le "
                             "lancement (art. 8).",
                             "Préparer les cahiers des charges (art. 29 ; allotissement si utile, art. 16).",
                             "Publier l'avis d'appel d'offres par voie de presse et sur le site des marchés publics "
                             "(TUNEPS), au moins 30 jours avant la date limite de réception des offres, 15 jours en "
                             "cas d'urgence justifiée (art. 53)."] + common_end
        out["seuil_art_50"] = {"position": check["position"], "explication": check["explanation"]}

    out["fractionnement"] = SPLIT_WARNING
    if chosen is not None and with_plan:  # the AFI plan is shown to the Super Admin and the DG only
        lines = _plan_lines(db, chosen, year)
        if lines:
            out["lignes_du_plan_AFI_de_meme_nature"] = lines
            out["fractionnement"] += (" Le plan AFI contient déjà des lignes de même nature : vérifier s'il faut "
                                      "regrouper le besoin avec elles.")
    return out
