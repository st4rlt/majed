"""Art. 50 thresholds of the simplified procedure (décret 2014-1039, texte initial). Plain code, no LLM.

Text (art. 50): "lorsque la valeur estimée de la commande toutes taxes comprises varie comme suit :
  de 200 000 à 500 000 dinars pour les travaux ; de 100 000 à 200 000 dinars pour les études et la fourniture
  de biens ou de services dans le secteur de l'informatique et des technologies de la communication ;
  de 100 000 à 300 000 dinars pour la fourniture de biens ou de services dans les autres secteurs ;
  de 50 000 à 100 000 dinars pour les études dans d'autres secteurs."
Commission: art. 51, commission d'achats spécifique aux marchés à procédure simplifiée (ouverture + évaluation).
"""
from enum import Enum

from app.rules import DECREE


class ThresholdNature(str, Enum):
    TRAVAUX = "TRAVAUX"
    ETUDES_INFO = "ETUDES_INFO"
    FOURNITURES_INFO = "FOURNITURES_INFO"
    FOURNITURES = "FOURNITURES"
    ETUDES = "ETUDES"


RANGES: dict[ThresholdNature, tuple[int, int, str]] = {
    ThresholdNature.TRAVAUX: (200_000, 500_000, "travaux"),
    ThresholdNature.ETUDES_INFO: (100_000, 200_000, "études — secteur informatique et TIC"),
    ThresholdNature.FOURNITURES_INFO: (100_000, 200_000, "fourniture de biens ou services — informatique et TIC"),
    ThresholdNature.FOURNITURES: (100_000, 300_000, "fourniture de biens ou de services — autres secteurs"),
    ThresholdNature.ETUDES: (50_000, 100_000, "études — autres secteurs"),
}

WARNING = ("Seuils du décret n° 2014-1039 dans sa version initiale (JORT n° 22 du 18/03/2014). Les modifications "
           "ultérieures (dont le décret 2018-416) ne sont pas intégrées : à vérifier sur la version consolidée. "
           "Les bornes sont prises comme incluses (« de … à … »), lecture à confirmer par l'administrateur juridique.")
SIMPLIFIED_COMMISSION = ("Commission d'achats spécifique aux marchés à procédure simplifiée, chargée de l'ouverture "
                         "et de l'évaluation des offres (art. 51).")
NORMAL_COMMISSION = ("Procédure simplifiée non applicable : commissions de la procédure d'appel d'offres "
                     "(ouverture puis évaluation des offres). Ne pas confondre avec la commission d'achats de l'art. 51.")


def fmt(n: float) -> str:
    return f"{n:,.3f}".replace(",", " ").replace(".", ",") + " DT"


def threshold_check(nature: ThresholdNature, amount_ttc: float) -> dict:
    lo, hi, label = RANGES[nature]
    if amount_ttc < lo:
        position, eligible = "SOUS_SEUIL", False
        commission = ("Montant inférieur au seuil de l'art. 50 : le décret ne prévoit pas ici la procédure "
                      "simplifiée ; la procédure applicable est à vérifier par l'administrateur juridique.")
    elif amount_ttc <= hi:
        position, eligible, commission = "DANS_LA_FOURCHETTE", True, SIMPLIFIED_COMMISSION
    else:
        position, eligible, commission = "AU_DESSUS", False, NORMAL_COMMISSION
    verdict = ("éligible à la procédure simplifiée" if eligible else "non éligible à la procédure simplifiée")
    return {"eligible": eligible, "position": position, "nature": nature.value, "nature_label": label,
            "amount_ttc": amount_ttc, "range": {"min": lo, "max": hi}, "article": "art. 50", "version": DECREE,
            "explanation": f"{fmt(amount_ttc)} TTC pour « {label} » : fourchette art. 50 de {fmt(lo)} à {fmt(hi)} "
                           f"→ {verdict}.",
            "commission": commission, "warning": WARNING}
