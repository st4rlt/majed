"""Enums shared with the frontend (docs/MAJED_contract.md). Same names on both sides."""
from enum import Enum


class Role(str, Enum):
    SUPER_ADMIN = "SUPER_ADMIN"  # official knowledge, legal validation, declaration decisions
    ADMIN_DG = "ADMIN_DG"  # assigns tasks, follows projects, alerts, reports
    AGENT_AFI = "AGENT_AFI"  # human AFI agent: verifies declarations, writes reports


class ProjectType(str, Enum):
    ENTREPRENEUR = "ENTREPRENEUR"
    INVESTISSEUR = "INVESTISSEUR"


class TenderNature(str, Enum):
    NORMALE = "NORMALE"  # عادية
    SIMPLIFIEE = "SIMPLIFIEE"  # وفق الإجراءات المبسطة (art. 50-51)
    CADRE = "CADRE"  # إطارية
    INCONNUE = "INCONNUE"


class AoStage(str, Enum):
    PLAN = "PLAN"
    PUBLICATION = "PUBLICATION"
    OUVERTURE = "OUVERTURE"
    EVALUATION = "EVALUATION"
    CONTROLE_CM = "CONTROLE_CM"
    CONSEIL_ADMIN = "CONSEIL_ADMIN"
    ATTRIBUE = "ATTRIBUE"
    CONTRAT_SIGNE = "CONTRAT_SIGNE"
    INFRUCTUEUX = "INFRUCTUEUX"


class MilestoneStatus(str, Enum):
    OPEN = "OPEN"
    DONE = "DONE"


class DeclarationStatus(str, Enum):
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    NEEDS_MORE_INFORMATION = "NEEDS_MORE_INFORMATION"
    REJECTED = "REJECTED"
    VERIFIED = "VERIFIED"
    PENDING_SUPER_ADMIN_APPROVAL = "PENDING_SUPER_ADMIN_APPROVAL"
    APPROVED = "APPROVED"
    PUBLISHED = "PUBLISHED"


class ReportVerdict(str, Enum):
    VERIFIED = "VERIFIED"
    NEEDS_MORE_INFORMATION = "NEEDS_MORE_INFORMATION"
    REJECTED = "REJECTED"


class DecisionKind(str, Enum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    MORE_INFO = "MORE_INFO"


class TaskStatus(str, Enum):
    TODO = "TODO"
    IN_PROGRESS = "IN_PROGRESS"
    DONE = "DONE"
    BLOCKED = "BLOCKED"


class Priority(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    URGENT = "URGENT"


class AlertLevel(str, Enum):
    T_MINUS_5 = "T_MINUS_5"
    T = "T"
    T_PLUS_5 = "T_PLUS_5"


class AlertStatus(str, Enum):
    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    CLOSED = "CLOSED"


class DeadlineCategory(str, Enum):
    REGLEMENTAIRE = "REGLEMENTAIRE"
    INTERNE_AFI = "INTERNE_AFI"
    CONTRACTUEL = "CONTRACTUEL"
    INDICATIF = "INDICATIF"


class DayUnit(str, Enum):
    CALENDAR = "CALENDAR"
    WORKING = "WORKING"


class SourceRank(str, Enum):
    REGLEMENTAIRE = "REGLEMENTAIRE"
    DOCTRINE_ONMP = "DOCTRINE_ONMP"
    INTERNE_AFI = "INTERNE_AFI"
    CONTRACTUEL = "CONTRACTUEL"


class SourceStatus(str, Enum):
    EN_VIGUEUR = "EN_VIGUEUR"
    MODIFIE = "MODIFIE"
    ABROGE = "ABROGE"
    PROJET = "PROJET"
    NON_CONFIRME = "NON_CONFIRME"


class PublishStatus(str, Enum):
    DRAFT = "DRAFT"
    PENDING_SUPER_ADMIN_APPROVAL = "PENDING_SUPER_ADMIN_APPROVAL"
    PUBLISHED = "PUBLISHED"
    REJECTED = "REJECTED"


class AnswerLabel(str, Enum):
    VALIDE = "VALIDE"
    DECLARE_NON_VALIDE = "DECLARE_NON_VALIDE"
    RECOMMANDATION_IA = "RECOMMANDATION_IA"
