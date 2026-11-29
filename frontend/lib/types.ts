// Contract types — same names as backend/app/enums.py and docs/MAJED_contract.md.

export const ROLES = ["SUPER_ADMIN", "ADMIN_DG", "AGENT_AFI"] as const;
export type Role = (typeof ROLES)[number];

export type ProjectType = "ENTREPRENEUR" | "INVESTISSEUR";
export type TenderNature = "NORMALE" | "SIMPLIFIEE" | "CADRE" | "INCONNUE";
export type AoStage =
  | "PLAN"
  | "PUBLICATION"
  | "OUVERTURE"
  | "EVALUATION"
  | "CONTROLE_CM"
  | "CONSEIL_ADMIN"
  | "ATTRIBUE"
  | "CONTRAT_SIGNE"
  | "INFRUCTUEUX";
export type MilestoneStatus = "OPEN" | "DONE";
export type DeclarationStatus =
  | "SUBMITTED"
  | "UNDER_REVIEW"
  | "NEEDS_MORE_INFORMATION"
  | "REJECTED"
  | "VERIFIED"
  | "PENDING_SUPER_ADMIN_APPROVAL"
  | "APPROVED"
  | "PUBLISHED";
export type ReportVerdict = "VERIFIED" | "NEEDS_MORE_INFORMATION" | "REJECTED";
export type DecisionKind = "APPROVE" | "REJECT" | "MORE_INFO";
export type TaskStatus = "TODO" | "IN_PROGRESS" | "DONE" | "BLOCKED";
export type Priority = "LOW" | "MEDIUM" | "HIGH" | "URGENT";
export type AlertLevel = "T_MINUS_5" | "T" | "T_PLUS_5";
export type AlertStatus = "OPEN" | "ACKNOWLEDGED" | "CLOSED";
export type DeadlineCategory = "REGLEMENTAIRE" | "INTERNE_AFI" | "CONTRACTUEL" | "INDICATIF";
export type DayUnit = "CALENDAR" | "WORKING";
export type SourceRank = "REGLEMENTAIRE" | "DOCTRINE_ONMP" | "INTERNE_AFI" | "CONTRACTUEL";
export type SourceStatus = "EN_VIGUEUR" | "MODIFIE" | "ABROGE" | "PROJET" | "NON_CONFIRME";
export type PublishStatus = "DRAFT" | "PENDING_SUPER_ADMIN_APPROVAL" | "PUBLISHED" | "REJECTED";
export type AnswerLabel = "VALIDE" | "DECLARE_NON_VALIDE" | "RECOMMANDATION_IA";

export interface Me {
  id: number;
  name: string;
  email: string;
  role: Role;
  permissions: string[];
}

export interface LoginResult {
  token: string;
  user: Me;
}

/** Lists: GET /x?page=&page_size= */
export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

/** Every error body: {error, fields?} */
export interface ApiErrorBody {
  error: string;
  fields?: string[];
}
