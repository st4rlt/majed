// Response shapes — docs/MAJED_contract.md § Shapes (same field names as backend/app/serializers.py).
import type {
  AlertLevel,
  AlertStatus,
  AnswerLabel,
  AoStage,
  DayUnit,
  DeadlineCategory,
  DeclarationStatus,
  DecisionKind,
  MilestoneStatus,
  Priority,
  ProjectType,
  PublishStatus,
  ReportVerdict,
  Role,
  SourceRank,
  SourceStatus,
  TaskStatus,
  TenderNature,
} from "./types";

export type Ref = { id: number; name: string };
export type MarketKind = "TRAVAUX" | "ETUDES" | "FOURNITURES";
export type ProjectStatus = "EN_ATTENTE_CONTRAT" | "EN_COURS" | "SUSPENDU" | "RECEPTION_PROVISOIRE" | "CLOTURE";
export const PROJECT_STATUSES: ProjectStatus[] = [
  "EN_ATTENTE_CONTRAT",
  "EN_COURS",
  "SUSPENDU",
  "RECEPTION_PROVISOIRE",
  "CLOTURE",
];
export type LotStatus = "EN_COURS" | "ATTRIBUE_ATTENTE_CONTRAT" | "INFRUCTUEUX" | "CONTRAT_SIGNE";

export interface TenderSummary {
  id: number;
  plan_no: string;
  ref: string | null;
  object: string;
  nature: TenderNature;
  market_kind: MarketKind | null;
  stage: AoStage;
  contract_days: number | null;
  validity_deadline: string | null;
  next_deadline: string | null;
  open_alerts: number;
  lots: number;
  awarded_lots: number;
}
export interface TenderLot {
  id: number;
  tender_id: number;
  lot_no: number | null;
  label: string | null;
  winner: string | null;
  amount_dt: number | null;
  status: LotStatus;
  cm_number: string | null;
  cm_observation: string | null;
  ca_number: string | null;
  ca_observation: string | null;
  project_id: number | null;
}
export interface TenderEvent {
  id: number;
  lot_id: number | null;
  phase: AoStage;
  kind: string;
  date: string | null;
  raw_value: string | null;
  source_cell: string;
}
export interface Tender extends Omit<TenderSummary, "lots"> {
  lots: TenderLot[];
  lot_count: number;
  events: TenderEvent[];
  milestones: Milestone[];
  progress_text: string | null;
  dg_authorization_required: boolean | null;
  estimated_amount_ttc: number | null;
  validation: PublishStatus;
  source: { file: string | null; row: number | null; import_run_id: number | null } | null;
}
export interface DeadlineRule {
  id: number;
  code: string;
  title: string;
  category: DeadlineCategory;
  article: string | null;
  version: string | null;
  trigger: string;
  days: number;
  unit: DayUnit;
  direction: "after" | "before" | "min_after";
  applies_to: string;
  active: boolean;
  note_ref: string | null;
  note_date: string | null;
  comment: string | null;
}
export interface DeadlineExtension {
  id: number;
  old_deadline: string;
  new_deadline: string;
  reason: string;
  document_ref: string;
  by: Ref;
  at: string;
}
export interface Milestone {
  id: number;
  project_id: number | null;
  tender_id: number | null;
  title: string;
  deadline: string | null;
  trigger_date: string | null;
  status: MilestoneStatus;
  days_late: number;
  rule: DeadlineRule | null;
  calculation: string | null;
  responsible: Ref | null;
  done_at: string | null;
  extensions: DeadlineExtension[];
}
export interface ProjectSummary {
  id: number;
  type: ProjectType;
  title: string;
  company: string | null;
  investor: string | null;
  tender_id: number | null;
  status: ProjectStatus;
  progress_pct: number;
  milestones: number;
  late_milestones: number;
  open_alerts: number;
}
export interface Project extends Omit<ProjectSummary, "milestones"> {
  lot_id: number | null;
  lot_no: number | null;
  tender_ref: string | null;
  contract_amount: number | null;
  file_ref: string | null;
  land_ref: string | null;
  commitments: string | null;
  created_by: Ref | null;
  created_at: string;
  milestones: Milestone[];
}
export interface Alert {
  id: number;
  level: AlertLevel;
  status: AlertStatus;
  project: { id: number; title: string } | null;
  tender: { id: number; ref: string | null } | null;
  milestone: { id: number; title: string; status: MilestoneStatus };
  responsible: Ref | null;
  deadline: string;
  created_at: string;
  days_late: number;
  rule: {
    code: string;
    title: string;
    category: DeadlineCategory;
    category_label: string;
    article: string | null;
    version: string | null;
  } | null;
  calculation: string;
}
export type TaskEntity = "tender" | "project" | "declaration" | "milestone";
export interface Task {
  id: number;
  entity_type: TaskEntity;
  entity_id: number;
  title: string;
  assigned_to: Ref;
  assigned_by: Ref;
  priority: Priority;
  due_date: string | null;
  status: TaskStatus;
  instructions: string | null;
  result: string | null;
  created_at: string;
}
export interface Declaration {
  id: number;
  project_id: number;
  milestone_id: number;
  status: DeclarationStatus;
  description: string;
  submitted_by: Ref;
  submitted_at: string;
  attachments: { id: number; name: string; ref: string | null }[];
  assigned_to: Ref | null;
}
export interface AiAnalysis {
  id: number;
  label: "RECOMMANDATION_IA";
  constat: string;
  preuves: string[];
  references: string[];
  confiance: number;
  elements_manquants: string[];
  recommandation: string;
  model: string;
  requested_by: number;
  created_at: string;
}
export interface Report {
  id: number;
  author: Ref;
  verdict: ReportVerdict;
  observations: string;
  missing: string[];
  created_at: string;
}
export interface Decision {
  id: number;
  decided_by: Ref;
  decision: DecisionKind;
  comment: string | null;
  created_at: string;
}
export interface DeclarationHistory {
  action: string;
  by: Ref | null;
  at: string;
  from?: string;
  to?: string;
  comment?: string;
}
export interface DeclarationDetail extends Declaration {
  milestone: Milestone | null;
  project: { id: number; title: string; type: ProjectType } | null;
  ai_analyses: AiAnalysis[];
  reports: Report[];
  decisions: Decision[];
  history: DeclarationHistory[];
}
export interface LegalDoc {
  id: number;
  title: string;
  ref: string;
  article: string | null;
  rank: SourceRank;
  status: SourceStatus;
  version: string;
  effective_date: string | null;
  url: string | null;
  file: string | null;
  replaces_id: number | null;
  publish_status: PublishStatus;
  validated_by: Ref | number | null;
  created_at: string;
  text?: string;
}
export interface LegalHit {
  doc_id: number;
  text: string;
  score: number;
  title: string;
  ref: string;
  article: string | null;
  page: number | null;
  version: string;
  rank: SourceRank;
  status: SourceStatus;
  url: string | null;
  file: string | null;
  citation: string;
}
export interface UserRef {
  id: number;
  name: string;
  email: string;
  role: Role;
  active: boolean;
}
export type ThresholdNature = "TRAVAUX" | "ETUDES_INFO" | "FOURNITURES_INFO" | "FOURNITURES" | "ETUDES";
export const THRESHOLD_NATURES: ThresholdNature[] = ["TRAVAUX", "ETUDES_INFO", "FOURNITURES_INFO", "FOURNITURES", "ETUDES"];
export interface ThresholdResult {
  eligible: boolean;
  position: "SOUS_SEUIL" | "DANS_LA_FOURCHETTE" | "AU_DESSUS";
  nature: ThresholdNature;
  nature_label: string;
  amount_ttc: number;
  range: { min: number; max: number };
  article: string;
  version: string;
  explanation: string;
  commission: string;
  warning: string;
}
export interface DashboardSummary {
  tenders_by_stage: Record<AoStage, number>;
  projects_by_type: Record<ProjectType, number>;
  late_milestones: number;
  pending_declarations: number;
  pending_approvals: number;
  alerts: Record<AlertLevel, number>;
  tenders_in_plan_not_launched: number;
  data_as_of: string | null;
  updated_at: string;
}
export interface ImportResult {
  run_id: number;
  snapshot_date: string | null;
  counts: { tenders: number; launched: number; lots: number; events: number; projects: number };
  warnings: string[];
}
export interface AuditEntry {
  id: number;
  user: Ref | null;
  action: string;
  entity_type: string;
  entity_id: number | null;
  before_after: { before: unknown; after: unknown } | null;
  created_at: string;
}
export interface ChatSource {
  title: string;
  ref: string;
  url: string | null;
}
export interface ChatFinal {
  message: string;
  lang: string;
  script: string;
  labels: AnswerLabel[];
  sources: ChatSource[];
  log_id: number | null;
}
export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}
