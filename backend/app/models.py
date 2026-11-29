"""All tables (docs/MAJED_contract.md, "Data model"). Teammate ERD + additions for the Excel and the rules."""
from datetime import date, datetime, timezone
from typing import Any, Optional

from sqlalchemy import (JSON, Boolean, Date, DateTime, Enum, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.enums import (AlertLevel, AlertStatus, AoStage, DayUnit, DeadlineCategory, DecisionKind,
                       DeclarationStatus, MilestoneStatus, Priority, ProjectType, PublishStatus, ReportVerdict,
                       Role, SourceRank, SourceStatus, TaskStatus, TenderNature)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _enum(e: type) -> Enum:
    return Enum(e, native_enum=False, length=40)


class User(Base):
    __tablename__ = "user"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(80))
    role: Mapped[Role] = mapped_column(_enum(Role))
    password_hash: Mapped[str] = mapped_column(String(200))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("user.id"), nullable=True)  # None = system
    action: Mapped[str] = mapped_column(String(60))  # e.g. "declaration.decide", "user.login"
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    before_after: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


# ---------- import + tenders ----------


class ImportRun(Base):
    """One Excel import: where the data came from, when, by whom, what was flagged."""
    __tablename__ = "import_run"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    file_name: Mapped[str] = mapped_column(String(200))
    sheet: Mapped[str] = mapped_column(String(100))
    sha256: Mapped[str] = mapped_column(String(64))
    snapshot_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)  # date written in the sheet
    imported_by: Mapped[Optional[int]] = mapped_column(ForeignKey("user.id"), nullable=True)
    counts: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Tender(Base):
    __tablename__ = "tender"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_no: Mapped[Optional[int]] = mapped_column(Integer, unique=True, nullable=True)  # N° in the annual plan
    ref: Mapped[Optional[str]] = mapped_column(String(20), index=True, nullable=True)  # "16/2026"; None = not launched
    object: Mapped[str] = mapped_column(Text)
    nature: Mapped[TenderNature] = mapped_column(_enum(TenderNature), default=TenderNature.INCONNUE)
    stage: Mapped[AoStage] = mapped_column(_enum(AoStage), default=AoStage.PLAN)
    progress_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # raw "Progression" cells
    # TRAVAUX / ETUDES / FOURNITURES, read from the first word of the Arabic object; None when unclear
    market_kind: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    contract_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    validity_deadline: Mapped[Optional[date]] = mapped_column(Date, nullable=True)  # J120
    dg_authorization_required: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    estimated_amount_ttc: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # for art. 50 checks
    validation: Mapped[PublishStatus] = mapped_column(_enum(PublishStatus), default=PublishStatus.PUBLISHED)
    source_file: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    source_row: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    import_run_id: Mapped[Optional[int]] = mapped_column(ForeignKey("import_run.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    lots: Mapped[list["TenderLot"]] = relationship(back_populates="tender", cascade="all, delete-orphan",
                                                   order_by="TenderLot.id")
    events: Mapped[list["TenderEvent"]] = relationship(back_populates="tender", cascade="all, delete-orphan",
                                                       order_by="TenderEvent.date")


class TenderLot(Base):
    __tablename__ = "tender_lot"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tender_id: Mapped[int] = mapped_column(ForeignKey("tender.id"), index=True)
    lot_no: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # None = single-lot tender
    label: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)  # raw "القسط 2 04/2026"
    winner: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    amount_dt: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(30))  # ATTRIBUE_ATTENTE_CONTRAT, INFRUCTUEUX, EN_COURS, CONTRAT_SIGNE
    cm_number: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    cm_observation: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    ca_number: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    ca_observation: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    source_row: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    tender: Mapped[Tender] = relationship(back_populates="lots")


class TenderEvent(Base):
    """A dated step of the tender, read from one Excel cell (kept raw for traceability)."""
    __tablename__ = "tender_event"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tender_id: Mapped[int] = mapped_column(ForeignKey("tender.id"), index=True)
    lot_id: Mapped[Optional[int]] = mapped_column(ForeignKey("tender_lot.id"), nullable=True)
    phase: Mapped[AoStage] = mapped_column(_enum(AoStage))
    kind: Mapped[str] = mapped_column(String(40))  # plan_insertion, tuneps_insertion, opening, ...
    date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    raw_value: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    source_cell: Mapped[Optional[str]] = mapped_column(String(12), nullable=True)  # e.g. "O8"

    tender: Mapped[Tender] = relationship(back_populates="events")


# ---------- legal knowledge + deadline rules ----------


class LegalDoc(Base):
    __tablename__ = "legal_doc"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    ref: Mapped[str] = mapped_column(String(120))  # "Décret n° 2014-1039"
    article: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    rank: Mapped[SourceRank] = mapped_column(_enum(SourceRank))
    status: Mapped[SourceStatus] = mapped_column(_enum(SourceStatus), default=SourceStatus.NON_CONFIRME)
    version: Mapped[str] = mapped_column(String(120))
    effective_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    file: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    replaces_id: Mapped[Optional[int]] = mapped_column(ForeignKey("legal_doc.id"), nullable=True)
    publish_status: Mapped[PublishStatus] = mapped_column(_enum(PublishStatus), default=PublishStatus.DRAFT)
    validated_by: Mapped[Optional[int]] = mapped_column(ForeignKey("user.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DeadlineRule(Base):
    __tablename__ = "deadline_rule"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    title: Mapped[str] = mapped_column(String(300))
    category: Mapped[DeadlineCategory] = mapped_column(_enum(DeadlineCategory))
    article: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    version: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    trigger: Mapped[str] = mapped_column(String(300))  # the event the count starts from
    days: Mapped[int] = mapped_column(Integer)
    unit: Mapped[DayUnit] = mapped_column(_enum(DayUnit))
    direction: Mapped[str] = mapped_column(String(10), default="after")  # "after" or "before" the trigger
    applies_to: Mapped[str] = mapped_column(String(30))  # tender, project_entrepreneur, project, ...
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    note_ref: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)  # DG note for internal rules
    note_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    validated_by: Mapped[Optional[int]] = mapped_column(ForeignKey("user.id"), nullable=True)
    legal_doc_id: Mapped[Optional[int]] = mapped_column(ForeignKey("legal_doc.id"), nullable=True)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


# ---------- projects ----------


class Project(Base):
    __tablename__ = "project"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    type: Mapped[ProjectType] = mapped_column(_enum(ProjectType))
    title: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(40))  # EN_ATTENTE_CONTRAT, EN_COURS, CLOTURE...
    # ENTREPRENEUR
    tender_id: Mapped[Optional[int]] = mapped_column(ForeignKey("tender.id"), nullable=True)
    lot_id: Mapped[Optional[int]] = mapped_column(ForeignKey("tender_lot.id"), unique=True, nullable=True)
    company: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    contract_amount: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    # INVESTISSEUR
    investor: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    file_ref: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)  # dossier d'acquisition
    land_ref: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)  # zone + lot
    commitments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("user.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    milestones: Mapped[list["Milestone"]] = relationship(back_populates="project", order_by="Milestone.id")


class Milestone(Base):
    __tablename__ = "milestone"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[Optional[int]] = mapped_column(ForeignKey("project.id"), index=True, nullable=True)
    tender_id: Mapped[Optional[int]] = mapped_column(ForeignKey("tender.id"), index=True, nullable=True)
    title: Mapped[str] = mapped_column(String(300))
    rule_id: Mapped[Optional[int]] = mapped_column(ForeignKey("deadline_rule.id"), nullable=True)
    trigger_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    deadline: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[MilestoneStatus] = mapped_column(_enum(MilestoneStatus), default=MilestoneStatus.OPEN)
    done_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    responsible_id: Mapped[Optional[int]] = mapped_column(ForeignKey("user.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped[Optional[Project]] = relationship(back_populates="milestones")
    rule: Mapped[Optional[DeadlineRule]] = relationship()


class DeadlineExtension(Base):
    __tablename__ = "deadline_extension"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    milestone_id: Mapped[int] = mapped_column(ForeignKey("milestone.id"), index=True)
    old_deadline: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    new_deadline: Mapped[date] = mapped_column(Date)
    reason: Mapped[str] = mapped_column(Text)
    document_ref: Mapped[str] = mapped_column(String(200))  # dated document required (spec 6.1)
    by_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Alert(Base):
    __tablename__ = "alert"
    __table_args__ = (UniqueConstraint("milestone_id", "level", "deadline", name="uq_alert_once"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    milestone_id: Mapped[int] = mapped_column(ForeignKey("milestone.id"), index=True)
    level: Mapped[AlertLevel] = mapped_column(_enum(AlertLevel))
    status: Mapped[AlertStatus] = mapped_column(_enum(AlertStatus), default=AlertStatus.OPEN)
    deadline: Mapped[date] = mapped_column(Date)  # the deadline this alert is about (new one after extension)
    days_late: Mapped[int] = mapped_column(Integer, default=0)
    calculation: Mapped[str] = mapped_column(Text)  # human-readable detail of the computation
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------- declarations workflow ----------


class Declaration(Base):
    __tablename__ = "declaration"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("project.id"), index=True)
    milestone_id: Mapped[int] = mapped_column(ForeignKey("milestone.id"), index=True)
    status: Mapped[DeclarationStatus] = mapped_column(_enum(DeclarationStatus), default=DeclarationStatus.SUBMITTED)
    description: Mapped[str] = mapped_column(Text)
    submitted_by: Mapped[int] = mapped_column(ForeignKey("user.id"))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    assigned_to: Mapped[Optional[int]] = mapped_column(ForeignKey("user.id"), nullable=True)

    attachments: Mapped[list["Attachment"]] = relationship(cascade="all, delete-orphan")


class Attachment(Base):
    __tablename__ = "attachment"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    declaration_id: Mapped[int] = mapped_column(ForeignKey("declaration.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    ref: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)  # document number or stored path


class Task(Base):
    __tablename__ = "task"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(20))  # tender | project | declaration | milestone
    entity_id: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(300))
    instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    assigned_to: Mapped[int] = mapped_column(ForeignKey("user.id"), index=True)
    assigned_by: Mapped[int] = mapped_column(ForeignKey("user.id"))
    priority: Mapped[Priority] = mapped_column(_enum(Priority), default=Priority.MEDIUM)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[TaskStatus] = mapped_column(_enum(TaskStatus), default=TaskStatus.TODO)
    result: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AiAnalysis(Base):
    """Draft from the AI. Label RECOMMANDATION_IA. Never changes a status."""
    __tablename__ = "ai_analysis"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    declaration_id: Mapped[int] = mapped_column(ForeignKey("declaration.id"), index=True)
    findings: Mapped[dict[str, Any]] = mapped_column(JSON)  # constat, preuves, references, manquants, recommandation
    confidence: Mapped[float] = mapped_column(Float)
    model: Mapped[str] = mapped_column(String(100))
    requested_by: Mapped[int] = mapped_column(ForeignKey("user.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Report(Base):
    __tablename__ = "report"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    declaration_id: Mapped[int] = mapped_column(ForeignKey("declaration.id"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    verdict: Mapped[ReportVerdict] = mapped_column(_enum(ReportVerdict))
    observations: Mapped[str] = mapped_column(Text)
    missing: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Decision(Base):
    __tablename__ = "decision"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    declaration_id: Mapped[int] = mapped_column(ForeignKey("declaration.id"), index=True)
    decided_by: Mapped[int] = mapped_column(ForeignKey("user.id"))
    decision: Mapped[DecisionKind] = mapped_column(_enum(DecisionKind))
    comment: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChatLog(Base):
    """One chat turn (question, answer, labels, sources). success=False = unanswered, to review."""
    __tablename__ = "chat_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("user.id"), nullable=True)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    lang: Mapped[str] = mapped_column(String(8))
    labels: Mapped[list[str]] = mapped_column(JSON, default=list)
    sources: Mapped[list[dict]] = mapped_column(JSON, default=list)
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
