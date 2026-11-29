"""Deadline rule catalogue (spec §VI + Annexe 2), checked against data/Décret-2014_1039-13-03-2014.pdf
(JORT n° 22, 18/03/2014, original text: the 2018-416 amendments are NOT applied).

direction:
  after      deadline = trigger + days
  before     deadline = trigger - days            (e.g. convene members before the opening)
  min_after  the next event must not happen before trigger + days (minimum delay, e.g. publicity)
Unit: the decree often says "jours" without "ouvrables". We store CALENDAR for those and say so in the
comment: the AFI legal admin confirms (spec 6.1: never presume the counting method silently).
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.enums import DayUnit, DeadlineCategory
from app.models import DeadlineRule

DECREE = "Décret n° 2014-1039 du 13/03/2014 (texte initial, JORT n° 22)"
UNIT_NOTE = "Le texte dit « jours » sans préciser : compté en jours calendaires, à confirmer par l'administrateur juridique."

R, I, C, X = (DeadlineCategory.REGLEMENTAIRE, DeadlineCategory.INTERNE_AFI, DeadlineCategory.CONTRACTUEL,
              DeadlineCategory.INDICATIF)
CAL, WORK = DayUnit.CALENDAR, DayUnit.WORKING

RULES: list[dict] = [
    # ----- passation (tender) -----
    dict(code="PLAN_PUBLICATION_30", title="Publication du plan prévisionnel au moins 30 jours avant le début de la procédure",
         category=R, article="art. 8", trigger="insertion au plan prévisionnel publié", days=30, unit=CAL,
         direction="min_after", applies_to="tender", comment="Sauf urgence impérieuse motivée. " + UNIT_NOTE),
    dict(code="PUBLICITE_AO_30", title="Délai minimum entre la publication de l'avis et la date limite de réception des offres",
         category=R, article="art. 53", trigger="publication de l'avis (insertion TUNEPS)", days=30, unit=CAL,
         direction="min_after", applies_to="tender",
         comment="Réductible à 15 jours en cas d'urgence dûment justifiée. Procédure simplifiée : délai raisonnable "
                 "fixé par l'acheteur public (art. 51), pas de valeur uniforme. " + UNIT_NOTE),
    dict(code="CONVOCATION_OUVERTURE_3JO", title="Convocation des membres de la commission d'ouverture des offres",
         category=R, article="art. 58", trigger="date d'ouverture des offres", days=3, unit=WORK,
         direction="before", applies_to="tender", comment="Le texte dit « trois jours ouvrables »."),
    dict(code="EVALUATION_REF_60", title="Évaluation technique et financière (délai maximum de référence, offres valables 120 jours)",
         category=R, article="art. 8 (tableau)", trigger="envoi des offres pour évaluation", days=60, unit=CAL,
         direction="after", applies_to="tender",
         comment="Délai de référence pour fixer les délais de passation. 20 jours si la validité des offres est de 60 jours. " + UNIT_NOTE),
    dict(code="EVALUATION_INTERNE_15", title="Établissement et transmission du rapport d'évaluation (délai interne AFI)",
         category=I, article=None, trigger="réception / transfert du dossier complet par le secrétariat", days=15,
         unit=WORK, direction="after", applies_to="tender", active=False,
         comment="Règle interne à confirmer par la note de la Direction générale (référence, date, point de départ). "
                 "Inactive tant que la note n'est pas versée et validée. Ce n'est pas un délai du décret 2014-1039."),
    dict(code="AVIS_CM_20", title="Avis de la commission de contrôle des marchés sur le rapport d'évaluation",
         category=R, article="art. 72", trigger="réception par la commission du dossier complet (documents et éclaircissements)",
         days=20, unit=CAL, direction="after", applies_to="tender",
         comment="Le délai court à partir du dossier complet, pas de la première réception. Date de soumission au CM "
                 "utilisée par défaut, à corriger si des compléments ont été demandés. " + UNIT_NOTE),
    dict(code="APPROBATION_SIGNATURE_REF_10", title="Approbation et signature du projet de marché (délai maximum de référence)",
         category=R, article="art. 8 (tableau)", trigger="avis favorable de la commission de contrôle", days=10, unit=CAL,
         direction="after", applies_to="tender", comment=UNIT_NOTE),
    dict(code="VALIDITE_OFFRES_120", title="Validité des offres (J120)",
         category=C, article="dossier d'appel d'offres", trigger="lendemain de la date limite de réception des offres",
         days=120, unit=CAL, direction="after", applies_to="tender",
         comment="Durée fixée par le dossier de chaque appel d'offres (référence art. 8 : 60 ou 120 jours). "
                 "Valeur lue dans le tableau de suivi AFI (colonne J120)."),
    dict(code="RAPPEL_J120_MOINS_45", title="Rappel avant expiration de la validité des offres (J120 - 45)",
         category=X, article=None, trigger="date J120", days=45, unit=CAL, direction="before", applies_to="tender",
         comment="Paramètre d'alerte du tableau de suivi AFI (colonne « J120 (-45j) »). Indicateur de gestion, pas une obligation juridique."),
    # ----- exécution (project) -----
    dict(code="DECOMPTE_TRAVAUX_8", title="Constatation et acceptation du projet de décompte provisoire (travaux)",
         category=R, article="art. 101", trigger="terme fixé par le marché, à défaut demande du titulaire", days=8,
         unit=CAL, direction="after", applies_to="project",
         comment="Le retard ouvre droit à des intérêts moratoires. " + UNIT_NOTE),
    dict(code="CONSTATATION_FOURNITURES_15", title="Constatation des fournitures de biens et services",
         category=R, article="art. 101", trigger="livraison des biens ou services", days=15, unit=CAL,
         direction="after", applies_to="project", comment=UNIT_NOTE),
    dict(code="NOTIF_MOTIFS_15", title="Notification des motifs empêchant l'acompte ou le paiement pour solde",
         category=R, article="art. 102", trigger="constatation des prestations", days=15, unit=CAL,
         direction="after", applies_to="project", comment=UNIT_NOTE),
    dict(code="MANDATEMENT_30", title="Mandatement des sommes dues au titulaire",
         category=R, article="art. 103", trigger="constatation des droits ou régularisation du dossier", days=30,
         unit=CAL, direction="after", applies_to="project",
         comment="45 jours pour les bâtiments civils réalisés par maître d'ouvrage délégué. " + UNIT_NOTE),
    dict(code="PAIEMENT_COMPTABLE_15", title="Paiement par le comptable public ou l'agent habilité",
         category=R, article="art. 103", trigger="réception de l'ordre de paiement (pièces complètes)", days=15,
         unit=CAL, direction="after", applies_to="project", comment=UNIT_NOTE),
    dict(code="REGLEMENT_DEFINITIF_90", title="Soumission du règlement définitif à la commission de contrôle",
         category=R, article="art. 104", trigger="réception définitive des prestations", days=90, unit=CAL,
         direction="after", applies_to="project", comment=UNIT_NOTE),
    dict(code="REGLEMENT_DEFINITIF_EXAMEN_20", title="Examen du dossier de règlement définitif par la commission",
         category=R, article="art. 104", trigger="réception de toutes les pièces et éclaircissements requis", days=20,
         unit=CAL, direction="after", applies_to="project", comment=UNIT_NOTE),
]


def seed_rules(db: Session) -> int:
    """Insert missing rules (never overwrites a rule an admin has changed or activated). Returns how many were added."""
    added = 0
    for spec in RULES:
        if db.scalar(select(DeadlineRule).where(DeadlineRule.code == spec["code"])):
            continue
        version = DECREE if spec["category"] == R and spec["article"] and spec["article"].startswith("art.") else None
        db.add(DeadlineRule(version=version, active=spec.get("active", True),
                            **{k: v for k, v in spec.items() if k != "active"}))
        added += 1
    db.commit()
    return added
