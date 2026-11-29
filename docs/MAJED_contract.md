# MAJED — API contract v1 (frozen at step 0)

Backend and frontend use **the same names**. Source of truth for enums: `backend/app/enums.py`
(mirrored in `frontend/lib/types.ts`). Any change: tell both sides, update both files and this page.

## Conventions
- JSON everywhere. Dates `YYYY-MM-DD`, date-times ISO 8601 with offset (`2026-11-16T09:30:00+01:00`).
- Ids are integers. Money in DT as numbers (`123819.738`).
- Lists: `GET /x?page=1&page_size=20&...` → `{items, total, page, page_size}`.
- Errors: `{"error": "message for the user", "fields"?: ["name", ...]}` with the HTTP code
  (401 not logged in, 403 role not allowed, 404 not found, 409 state conflict, 422 bad input, 500 internal).
  Never a stack trace.
- Auth: `Authorization: Bearer <token>` from `POST /auth/login`. **Every route checks the role on the server.**
- Every write adds an `audit_log` row.

## Enums
| Enum | Values |
|---|---|
| `Role` | `SUPER_ADMIN`, `ADMIN_DG`, `AGENT_AFI` |
| `ProjectType` | `ENTREPRENEUR`, `INVESTISSEUR` |
| `TenderNature` | `NORMALE` (عادية), `SIMPLIFIEE` (وفق الإجراءات المبسطة), `CADRE` (إطارية), `INCONNUE` |
| `AoStage` | `PLAN`, `PUBLICATION`, `OUVERTURE`, `EVALUATION`, `CONTROLE_CM`, `CONSEIL_ADMIN`, `ATTRIBUE`, `CONTRAT_SIGNE`, `INFRUCTUEUX` |
| `MilestoneStatus` | `OPEN`, `DONE` (late = computed, not stored) |
| `DeclarationStatus` | `SUBMITTED`, `UNDER_REVIEW`, `NEEDS_MORE_INFORMATION`, `REJECTED`, `VERIFIED`, `PENDING_SUPER_ADMIN_APPROVAL`, `APPROVED`, `PUBLISHED` |
| `ReportVerdict` | `VERIFIED`, `NEEDS_MORE_INFORMATION`, `REJECTED` |
| `DecisionKind` | `APPROVE`, `REJECT`, `MORE_INFO` |
| `TaskStatus` | `TODO`, `IN_PROGRESS`, `DONE`, `BLOCKED` |
| `Priority` | `LOW`, `MEDIUM`, `HIGH`, `URGENT` |
| `AlertLevel` | `T_MINUS_5`, `T`, `T_PLUS_5` |
| `AlertStatus` | `OPEN`, `ACKNOWLEDGED`, `CLOSED` |
| `DeadlineCategory` | `REGLEMENTAIRE`, `INTERNE_AFI`, `CONTRACTUEL`, `INDICATIF` |
| `DayUnit` | `CALENDAR`, `WORKING` |
| `SourceRank` | `REGLEMENTAIRE`, `DOCTRINE_ONMP`, `INTERNE_AFI`, `CONTRACTUEL` |
| `SourceStatus` | `EN_VIGUEUR`, `MODIFIE`, `ABROGE`, `PROJET`, `NON_CONFIRME` |
| `PublishStatus` | `DRAFT`, `PENDING_SUPER_ADMIN_APPROVAL`, `PUBLISHED`, `REJECTED` |
| `AnswerLabel` (chat) | `VALIDE`, `DECLARE_NON_VALIDE`, `RECOMMANDATION_IA` |

## Declaration state machine (only these moves; anything else → 409)
| From | Action (role) | To |
|---|---|---|
| — | submit (`AGENT_AFI`, `SUPER_ADMIN`) | `SUBMITTED` |
| `SUBMITTED` | start review (assigned `AGENT_AFI`) | `UNDER_REVIEW` |
| `UNDER_REVIEW` | report `VERIFIED` (assigned `AGENT_AFI`) | `VERIFIED` |
| `UNDER_REVIEW` | report `NEEDS_MORE_INFORMATION` | `NEEDS_MORE_INFORMATION` |
| `UNDER_REVIEW` | report `REJECTED` | `REJECTED` |
| `VERIFIED` | send to Super Admin (assigned `AGENT_AFI`) | `PENDING_SUPER_ADMIN_APPROVAL` |
| `PENDING_SUPER_ADMIN_APPROVAL` | decision `APPROVE` (`SUPER_ADMIN`) | `APPROVED` → milestone `DONE` |
| `PENDING_SUPER_ADMIN_APPROVAL` | decision `REJECT` | `REJECTED` |
| `PENDING_SUPER_ADMIN_APPROVAL` | decision `MORE_INFO` | `NEEDS_MORE_INFORMATION` |
| `NEEDS_MORE_INFORMATION` | complement (the submitter) | `SUBMITTED` |
| `APPROVED` | publish (`SUPER_ADMIN`) | `PUBLISHED` |

Assigning = `POST /tasks` with `entity_type: "declaration"` (sets `assigned_to`; the submitter can never be
the verifier). A Super Admin cannot decide on a declaration they submitted (409). `REJECT` and `MORE_INFO` need a
`comment` (≥ 5 chars). `APPROVE` sets the milestone `DONE` and closes its open alerts. One running declaration per
milestone (a new one only after `REJECTED`).
Alerts: T-5 / T / T+5 in calendar days around the milestone deadline; `INDICATIF` reminders get one `T`
alert, never "late". Recomputed at startup, after an import, a milestone change, an extension or a rule
activation, and by `POST /alerts/recompute`.
The AI never moves a status. `AI_ANALYSIS` rows are drafts. A submitted declaration does not stop the
deadline: alerts continue until `APPROVED`.

## Pages by role
Same matrix in `frontend/components/layout/AppShell.tsx` (`NAV`) and on the server (`require_role`): a page a role
cannot open shows a refusal, and the server refuses its data (403).

| Page | `SUPER_ADMIN` (decisions + administration) | `ADMIN_DG` (steering) | `AGENT_AFI` (own work) |
|---|---|---|---|
| Dashboard | approvals, legal base, rules, import, audit | tenders by stage, delays, alerts, task assignment | my tasks, my declarations, project alerts |
| Appels d'offres | ✅ | ✅ | ❌ |
| Projets | opens from a declaration (not in menu) | ✅ | ✅ |
| Déclarations | ✅ decides | ✅ assigns | ✅ assigned / own |
| Tâches | ❌ | ✅ | ✅ own |
| Alertes | opens (not in menu) | ✅ | ✅ project alerts |
| Base de connaissances | ✅ | ❌ (legal questions via the chat) | ❌ (via the chat) |
| Chat | ✅ | ✅ | ✅ (no tender / portfolio tools) |
| Historique (audit) | ✅ | ❌ | ❌ |

## Endpoints
| Method + path | Roles | Body / query → response |
|---|---|---|
| `GET /health` | all | → `{status}` |
| `POST /auth/login` | public | `{email, password}` → `{token, user: Me}` |
| `GET /me` | logged in | → `Me {id, name, email, role, permissions[]}` |
| `GET /tenders` | `SUPER_ADMIN`, `ADMIN_DG` | `?stage=&nature=&q=` → page of `TenderSummary` |
| `GET /tenders/{id}` | `SUPER_ADMIN`, `ADMIN_DG` | → `Tender` with `lots[]`, `events[]`, `milestones[]` |
| `POST /tenders`, `PATCH /tenders/{id}` | `SUPER_ADMIN` | tender fields → `Tender` |
| `POST /kb/import-excel` | `SUPER_ADMIN` | multipart `file` → `{run_id, snapshot_date, counts: {tenders, launched, lots, events, projects}, warnings[]}` |
| `GET /kb/sources` | `SUPER_ADMIN` | `?rank=&status=` → page of `LegalDoc` |
| `GET /kb/sources/{id}` | `SUPER_ADMIN` | → `LegalDoc` with `text` |
| `POST /kb/sources` | `SUPER_ADMIN` | `LegalDoc` fields → `LegalDoc` (`DRAFT`) |
| `POST /kb/sources/{id}/publish` | `SUPER_ADMIN` | → `LegalDoc` (`PUBLISHED`; the doc in `replaces_id` becomes `MODIFIE`) |
| `GET /kb/search` | `SUPER_ADMIN` | `?q=&k=` → `{items: LegalHit[]}` (PUBLISHED sources only; `[]` if nothing relevant) |
| `GET /kb/articles/{n}` | `SUPER_ADMIN` | → `LegalHit` (decree article n, 404 if not published) |
| `POST /kb/reindex` | `SUPER_ADMIN` | → 202 (also automatic after each publish) |
| `GET /projects` | all | `?type=&status=&q=` → page of `ProjectSummary` |
| `GET /projects/{id}` | all | → `Project` with `milestones[]` |
| `POST /projects`, `PATCH /projects/{id}` | `SUPER_ADMIN`, `ADMIN_DG` | → `Project` |
| `POST /projects/{id}/milestones` | `SUPER_ADMIN`, `ADMIN_DG` | `{title, deadline?, rule_id?, trigger_date?, responsible_id?}` → `Milestone` |
| `POST /milestones/{id}/extend` | `SUPER_ADMIN`, `ADMIN_DG` | `{new_deadline, reason, document_ref}` → `Milestone` |
| `GET /deadline-rules` | `SUPER_ADMIN`, `ADMIN_DG` | → `DeadlineRule[]` |
| `POST /deadline-rules/{id}/activate` | `SUPER_ADMIN` | `{note_ref, note_date}` → `DeadlineRule` (only `INTERNE_AFI` rules) |
| `GET /tasks` | `ADMIN_DG`, `AGENT_AFI` (own only) | `?mine=1&status=` → page of `Task` |
| `POST /tasks` | `ADMIN_DG` | `{entity_type, entity_id, assigned_to (AGENT_AFI), title?, priority, due_date, instructions}` → `Task` |
| `PATCH /tasks/{id}` | `ADMIN_DG`, assigned `AGENT_AFI` | `{status?, result?}` → `Task` |
| `POST /declarations` | `AGENT_AFI`, `SUPER_ADMIN` | `{milestone_id, description, attachments: [{name, ref}]}` → `Declaration` |
| `GET /declarations` | all (`AGENT_AFI`: assigned only) | `?status=&project_id=` → page of `Declaration` |
| `GET /declarations/{id}` | as above (else 404) | → `Declaration` with `milestone`, `project`, `ai_analyses[]`, `reports[]`, `decisions[]`, `history[]` |
| `POST /declarations/{id}/complement` | the submitter | `{description, attachments[]}` → `Declaration` (`SUBMITTED`) |
| `POST /declarations/{id}/start-review` | assigned `AGENT_AFI` | → `Declaration` |
| `POST /declarations/{id}/ai-analysis` | assigned `AGENT_AFI`, status `UNDER_REVIEW` | → `AiAnalysis` (draft, `RECOMMANDATION_IA`; 503 `{error}` if the LLM is down) |
| `POST /declarations/{id}/report` | assigned `AGENT_AFI` | `{verdict, observations, missing[]}` → `Declaration` |
| `POST /declarations/{id}/send` | assigned `AGENT_AFI` | → `Declaration` (`PENDING_SUPER_ADMIN_APPROVAL`) |
| `POST /declarations/{id}/decision` | `SUPER_ADMIN` | `{decision, comment}` → `Declaration` |
| `POST /declarations/{id}/publish` | `SUPER_ADMIN` | → `Declaration` |
| `GET /alerts` | all (`AGENT_AFI`: project alerts only, no tender alerts) | `?level=&status=&project_id=&tender_id=&category=` → page of `Alert` (most late first) |
| `POST /alerts/recompute` | `SUPER_ADMIN`, `ADMIN_DG` | → `{created, closed}` |
| `PATCH /alerts/{id}` | `SUPER_ADMIN`, `ADMIN_DG` | `{status, comment?}` → `Alert` (`CLOSED` refused 409 while the milestone is open on that deadline) |
| `GET /dashboard/summary` | `SUPER_ADMIN`, `ADMIN_DG` | → `DashboardSummary` |
| `POST /tools/threshold-check` | all | `{nature: TRAVAUX\|ETUDES_INFO\|FOURNITURES_INFO\|FOURNITURES\|ETUDES, amount_ttc}` → `ThresholdResult` |
| `GET /users` | `SUPER_ADMIN`, `ADMIN_DG` | `?role=` → `UserRef[]` (DG picks an agent) |
| `GET /audit` | `SUPER_ADMIN` | `?entity_type=&entity_id=&action=` → page of `AuditEntry` |
| `POST /chat` | logged in | `{message (≤500), history: {role: user\|assistant, content}[] (≤20), lang?: fr\|ar\|tn\|en}` → SSE `token` events `{text}`, then `final` (`ChatFinal`). Read-only tools: portfolio_summary, list_tenders, tender_status, late_items, project_status, pending_declarations, declaration_details, threshold_check, purchase_guide (purchase need → nature, TTC total computed by code, procedure art. 5 / 50–51 / 41–53, commission, steps, art. 9 warning; asks for the amount, never guesses a price), search_legal, get_decree_article, deadline_rules. An AGENT_AFI sees only their own declarations and is not offered (nor allowed to run) portfolio_summary, list_tenders, tender_status; late_items gives them project alerts only and purchase_guide no AFI plan lines. Each answer → `chat_log` |

## Shapes
```ts
TenderSummary { id, plan_no, ref: string|null /* null = in the plan, not launched */, object, nature: TenderNature,
                market_kind: "TRAVAUX"|"ETUDES"|"FOURNITURES"|null, stage: AoStage, contract_days: number|null,
                validity_deadline: date|null, next_deadline: date|null, open_alerts: number,
                lots: number, awarded_lots: number }
Tender        extends TenderSummary { lots: TenderLot[] /* replaces the count */, lot_count, events: TenderEvent[],
                milestones: Milestone[], progress_text, dg_authorization_required, estimated_amount_ttc,
                validation: PublishStatus, source: {file, row, import_run_id} }
TenderLot     { id, tender_id, lot_no: number|null, label: string|null, winner: string|null, amount_dt: number|null,
                status: "EN_COURS"|"ATTRIBUE_ATTENTE_CONTRAT"|"INFRUCTUEUX"|"CONTRAT_SIGNE",
                cm_number, cm_observation, ca_number, ca_observation, project_id: number|null }
TenderEvent   { id, lot_id: number|null, phase: AoStage, kind: string /* plan_insertion, not_in_plan, tuneps_insertion, opening,
                sent_to_evaluation, evaluation_report_received, cm_submission, ca_decision, pdg_signature, finance_registration */,
                date: datetime|null, raw_value: string|null, source_cell: string /* "O8" */ }
ProjectSummary{ id, type: ProjectType, title, company: string|null, investor: string|null, tender_id: number|null,
                status: "EN_ATTENTE_CONTRAT"|"EN_COURS"|"SUSPENDU"|"RECEPTION_PROVISOIRE"|"CLOTURE",
                progress_pct: number, milestones: number, late_milestones: number, open_alerts: number }
Project       extends ProjectSummary { lot_id, lot_no, tender_ref, contract_amount,   // ENTREPRENEUR (company required)
                file_ref, land_ref, commitments,                           // INVESTISSEUR (investor required)
                created_by: {id,name}|null, created_at, milestones: Milestone[] /* replaces the count */ }
Milestone     { id, project_id|null, tender_id|null, title, deadline: date|null, trigger_date: date|null,
                status: MilestoneStatus, days_late: number, rule: DeadlineRule|null,
                calculation: string|null /* "2026-11-02 + 20 jours calendaires = 2026-11-22 — art. 72" */,
                responsible: {id, name}|null, done_at, extensions: DeadlineExtension[] }
DeadlineRule  { id, code, title, category: DeadlineCategory, article: string|null, version: string|null,
                trigger, days, unit: DayUnit, direction: "after"|"before"|"min_after", applies_to, active: boolean,
                note_ref: string|null, note_date: date|null, comment: string|null }
DeadlineExtension { id, old_deadline, new_deadline, reason, document_ref, by: {id,name}, at }
Alert         { id, level: AlertLevel, status: AlertStatus, project: {id,title}|null, tender: {id,ref}|null,
                milestone: {id,title,status}, responsible: {id,name}|null, deadline, created_at,
                days_late /* 0 for INDICATIF reminders */,
                rule: {code, title, category, category_label, article, version}|null,
                calculation: string /* full readable computation + source + category */ }
Task          { id, entity_type: "tender"|"project"|"declaration"|"milestone", entity_id, title,
                assigned_to: {id,name}, assigned_by: {id,name}, priority: Priority, due_date,
                status: TaskStatus, instructions, result: string|null, created_at }
Declaration   { id, project_id, milestone_id, status: DeclarationStatus, description,
                submitted_by: {id,name}, submitted_at, attachments: {id,name,ref}[], assigned_to: {id,name}|null }
DeclarationHistory { action /* declaration.submit|assign|start_review|report|send|decision|publish|complement */,
                by: {id,name}, at, from?, to?, comment? }
AiAnalysis    { id, label: "RECOMMANDATION_IA", constat, preuves: string[], references: string[],
                confiance: number /* 0..0.7: the AI sees attachment names only */, elements_manquants: string[],
                recommandation /* starts with "Recommandation IA" */, model, requested_by, created_at }
Report        { id, author: {id,name}, verdict: ReportVerdict, observations, missing: string[], created_at }
Decision      { id, decided_by: {id,name}, decision: DecisionKind, comment, created_at }
LegalDoc      { id, title, ref, article: string|null, rank: SourceRank, status: SourceStatus,
                version, effective_date: date|null, url: string|null, file: string|null,
                replaces_id: number|null, publish_status: PublishStatus, validated_by, created_at,
                text?: string /* only in GET /kb/sources/{id} */ }
LegalHit      { doc_id, text, score, title /* "Décret 2014-1039, art. 72" */, ref, article, page /* guides */, version, rank: SourceRank,
                status: SourceStatus, url, file /* "data/Décret-….pdf#page=670" */,
                citation /* title — version: what the chat must quote */ }
UserRef       { id, name, email, role: Role, active }
ThresholdResult { eligible: boolean, position: "SOUS_SEUIL"|"DANS_LA_FOURCHETTE"|"AU_DESSUS", nature, nature_label,
                  amount_ttc, range: {min, max} /* bounds included */, article: "art. 50", version,
                  explanation, commission: string, warning: string /* always: check the consolidated version */ }
DashboardSummary { tenders_by_stage: Record<AoStage, number>, projects_by_type: Record<ProjectType, number>,
                   late_milestones, pending_declarations, pending_approvals,
                   alerts: Record<AlertLevel, number> /* OPEN only */, tenders_in_plan_not_launched,
                   data_as_of: date|null /* date written in the imported sheet */, updated_at }
ChatFinal     { message, lang, script /* latin|arabic */, labels: AnswerLabel[], sources: {title, ref, url|null}[],
                log_id /* success=false answers (LLM down, unchecked number) are a fixed fallback text */ }
AuditEntry    { id, user: {id,name}|null, action, entity_type, entity_id, before_after: {before, after}|null, created_at }
```

## Data model (tables)
`user`, `tender`, `tender_lot`, `tender_event`, `project`, `milestone`, `deadline_rule`, `deadline_extension`,
`alert` (unique `milestone_id` + `level` + `deadline`: one alert per level per deadline; an extension gives a new deadline, old alerts stay in history), `declaration`, `attachment`, `task`, `ai_analysis`, `report`,
`decision`, `legal_doc` (`replaces_id` → version chain), `audit_log`, `import_run` (file, sha256, sheet date, counts, warnings). Diagram: `docs/MAJED_PLAN_4H.md` §1b.
