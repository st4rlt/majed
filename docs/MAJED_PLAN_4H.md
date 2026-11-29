# MAJED — 4-hour plan to a working demo

Sources read: `docs/CC_AFI_assistant AI vérifiée.doc` (AFI spec, public procurement, decree 2014-1039),
`docs/as .xlsx` (= `- version 1.1.xlsx`, same file: AFI tender tracking table 2026),
`MAJED_Repartition_Travail_Backend_Frontend.md` (team split), and the Dalila repo (`D:\dev\dalila`).

## 0. Facts that shape the plan

- `majed/backend` and `majed/frontend` are **empty**. `majed/CLAUDE.md` and `README.md` are still Dalila's.
- The team doc says "Prisma / NestJS". Our real code is **Dalila: FastAPI + LangGraph + Next.js 16**.
  "Adapt the existing project" = reuse Dalila's code. **No NestJS rewrite in 4 hours.**
- Reusable from Dalila as is: `app/config.py`, `app/auth.py` (PBKDF2 + signed tokens, add a `role`),
  `agent/llm.py` (OpenRouter + fallback), `agent/language.py` (fr / ar / Tunisian + arabizi), SSE `/chat`,
  `agent/guards.py` (number guard), `tools/knowledge.py` + `scripts/build_index.py` (BM25 + e5 hybrid search),
  frontend design system (`components/ui/*`, AFI colors, Tajawal, i18n fr/ar/en, RTL), `lib/chat/sse.ts`, `ChatPanel`.
- **Real data we have:** the Excel sheet `آجال الصفقات`: 20 tenders (AO 01/2026 … 20/2026), ~54 rows with lots
  (أقساط), dates as Excel serials, columns: reference, object (Arabic), nature (عادية / وفق الإجراءات المبسطة /
  إطارية), contract days, progress text, plan date, TUNEPS insertion, opening, sent for evaluation, "15 jours de
  dépouillement", report received, DG authorisation, J60/J90/J120 validity, CM/CSM number + date + observations,
  winner, board (CA) number/date, PDG signature, registration, contract amount. Snapshot date in the sheet = 16/11/2026.
- **No real investor-project data.** Investor projects are created in the UI (no fake seed).
- **Decree text: `data/Décret-2014_1039-13-03-2014.pdf`** (JORT n° 22 of 18/03/2014, French, text layer OK,
  art. 1–194 extractable with `pdftotext -enc UTF-8`). It is the **original 2014 version**: the 2018-416
  amendments are not in it → store it as `version = "2014 (texte initial)"` and add 2018-416 from
  https://www.marchespublics.gov.tn/fr/legislation when reachable (also guides + FAQ, rank `DOCTRINE_ONMP`).
  Art. 50 thresholds in the PDF match the spec (200–500k travaux, 100–200k informatique, 100–300k
  fournitures, 50–100k études).
- Spec hard rules we must show: cite article + version (BF02); label légal / contractuel / interne / recommandation
  (BF03); art. 50 thresholds tested at the bounds (BF04); never confuse the commissions (BF05); deterministic
  deadline engine (§VI, Annexe 2); the internal 15-day evaluation delay is **internal, inactive until a DG note is
  validated**; art. 104 = 90 days + 20 days; the AI never approves / signs / pays (BF18).

## 1. Shared contract (freeze in step 0, both sides use the same names)

Enums
- `Role`: `SUPER_ADMIN`, `ADMIN_DG`, `AGENT_AFI` (external actor: **not built**, decision pending — team doc §9.1).
  `AGENT_AFI` = a **human** AFI agent. The "AI agents" are not users: they produce `AI_ANALYSIS` rows only.
  `SUPER_ADMIN` also plays the spec's "administrateur juridique" (validates texts and deadline rules).
- `ProjectType`: `ENTREPRENEUR`, `INVESTISSEUR`
- `AoStage` (from the Excel columns): `PLAN`, `PUBLICATION`, `OUVERTURE`, `EVALUATION`, `CONTROLE_CM`,
  `CONSEIL_ADMIN`, `ATTRIBUE`, `CONTRAT_SIGNE`, `INFRUCTUEUX`
- `DeclarationStatus`: `SUBMITTED`, `UNDER_REVIEW`, `NEEDS_MORE_INFORMATION`, `REJECTED`, `VERIFIED`,
  `PENDING_SUPER_ADMIN_APPROVAL`, `APPROVED`, `PUBLISHED`
- `TaskStatus`: `TODO`, `IN_PROGRESS`, `DONE`, `BLOCKED`; `Priority`: `LOW`, `MEDIUM`, `HIGH`, `URGENT`
- `AlertLevel`: `T_MINUS_5`, `T`, `T_PLUS_5`; `AlertStatus`: `OPEN`, `ACKNOWLEDGED`, `CLOSED`
- `DeadlineCategory`: `REGLEMENTAIRE`, `INTERNE_AFI`, `CONTRACTUEL`, `INDICATIF`; `DayUnit`: `CALENDAR`, `WORKING`
- `SourceRank`: `REGLEMENTAIRE`, `DOCTRINE_ONMP`, `INTERNE_AFI`, `CONTRACTUEL`;
  `SourceStatus`: `EN_VIGUEUR`, `MODIFIE`, `ABROGE`, `PROJET`, `NON_CONFIRME`;
  `PublishStatus`: `DRAFT`, `PENDING_SUPER_ADMIN_APPROVAL`, `PUBLISHED`, `REJECTED`
- Chat answer label: `VALIDE`, `DECLARE_NON_VALIDE`, `RECOMMANDATION_IA`

Endpoints (JSON, ISO 8601 dates, lists `{items, total, page, page_size}`, errors `{error, fields?}`)
- `POST /auth/login`, `GET /me` → `{id, name, role, permissions[]}`
- `GET /aos`, `GET /aos/{id}`, `POST /aos`, `PATCH /aos/{id}` (SUPER_ADMIN), `POST /kb/import-excel` (SUPER_ADMIN)
- `GET /kb/sources`, `POST /kb/sources`, `POST /kb/sources/{id}/publish` (SUPER_ADMIN only)
- `GET /projects?type=&status=`, `GET /projects/{id}`, `POST /projects`, `PATCH /projects/{id}`
- `GET/POST /projects/{id}/milestones`, `POST /milestones/{id}/extend` (`{new_due, reason, document}`)
- `GET /tasks?mine=1`, `POST /tasks` (ADMIN_DG), `PATCH /tasks/{id}`
- `POST /declarations`, `GET /declarations?status=`, `GET /declarations/{id}` (with transitions)
- `POST /declarations/{id}/verify` (AGENT_AFI: report + verdict), `POST /declarations/{id}/ai-analysis` (AGENT_AFI: draft)
- `POST /declarations/{id}/decision` (SUPER_ADMIN: `APPROVE | REJECT | MORE_INFO`)
- `GET /alerts?level=&status=`, `POST /alerts/recompute`, `PATCH /alerts/{id}`
- `GET /dashboard/summary` (counts per stage, late, pending, alerts — every number traceable to rows)
- `POST /tools/threshold-check` (art. 50), `GET /audit?entity=`
- `POST /chat` (Dalila SSE contract, final event adds `labels[]` and `sources[]`)

## 1b. Teammate work — review and merge

**Flow diagram (governance loop):** matches the strategy (roles → question / knowledge → AI → human
validation → log + recompute deadlines → DG dashboard). Two fixes:
- "compute" must leave the AI box: deadlines, art. 50 thresholds and alerts come from a **deterministic rules
  engine** (spec §XII, Annexe 2.5). The AI only searches, drafts and explains.
- "Super admin" and "Legal admin" are one role (`SUPER_ADMIN`) for the 4-hour build; keep the label
  "validation juridique" in the UI.

**ERD:** good base, adopted. Best ideas kept: separate `AI_ANALYSIS` / `REPORT` / `DECISION` tables (clear
who did what: AI recommends, agent verifies, Super Admin decides), `DEADLINE_EXTENSION` history,
`LEGAL_DOC.replaces_id` (version chain → spec's "temporal version" test), `AUDIT_LOG.before_after`,
state history through the audit log (no extra transitions table). Additions needed:

| Table | Add | Why |
|---|---|---|
| `tender` | `nature` (normale / simplifiée / cadre), `stage` (`AoStage`), `object`, `contract_days` | Excel columns; art. 50 path |
| `tender_lot` (new) | `tender_id`, `lot_no`, `winner`, `amount_dt`, `status` | the Excel awards **per lot** (أقساط); project links to a lot |
| `tender_event` (new) | `tender_id`, `phase`, `date`, `raw_value`, `source_row` | plan / TUNEPS / opening / evaluation / CM / CA / signature dates, traceable |
| `project` | `lot_id`, `investor`, `land_ref`, `contract_amount`, `status` | two types need different fields |
| `milestone` | `tender_id` (nullable), `rule_id`, `responsible_id`, `trigger_date`, `title` | tender-phase deadlines (J120, art. 72) live on tenders, not projects |
| `deadline_rule` (new) | `category`, `article`, `version`, `trigger`, `days`, `unit`, `active`, `validated_by` | spec Annexe 2.2; internal 15 days inactive until validated |
| `alert` | `status`, `created_at`, `rule_id`, `calculation`, unique(`milestone_id`, `level`) | no duplicates, show the calculation |
| `task` | `entity_type` + `entity_id` (not only declaration), `priority`, `due_date`, `status`, `result` | DG assigns tasks on tenders / projects too |
| `declaration` | `submitted_by`, `submitted_at`, `description` | author + date (team doc BE-05) |
| `legal_doc` | `title`, `ref`, `article`, `rank` (`SourceRank`), `status`, `version`, `url`, `file` | BF02 / BF17 citation |

## 2. Step plan (H = hours from start)

Lanes: **BE** (backend), **FE** (frontend), **KB** (legal knowledge + tests; the 3rd person, or BE after step 4).
Each step ends with a run + test + commit. Mark ✅ / partial / blocked in `PROGRESS.md`.

### Step 0 — Setup and contract freeze · H0:00–0:20 · everyone
- `git init` in `majed/`, copy Dalila's `.gitignore`, rewrite `CLAUDE.md` + `README.md` for MAJED.
- BE: copy Dalila `backend/` skeleton (config, auth, llm, language, knowledge, SSE chat, tests setup).
  **Database: SQLite + SQLAlchemy** (one file, no Docker, no migration tooling) — fastest for new tables.
- FE: copy Dalila `frontend/` shell (ui components, theme, i18n, sse, ChatPanel); drop the map.
- Write `docs/MAJED_contract.md` from section 1. FE starts on mocks that match it.

### Step 1 — Data model + real Excel import · H0:20–0:55 · BE
- Tables (teammate ERD + our additions, see "Data model" below): `user`, `tender`, `tender_lot`,
  `tender_event`, `project`, `milestone`, `deadline_rule`, `deadline_extension`, `alert`, `declaration`,
  `attachment`, `task`, `ai_analysis`, `report`, `decision`, `legal_doc`, `audit_log`.
- `scripts/import_excel.py`: parse `آجال الصفقات` (Excel serials → ISO dates, lots, "صاحب الصفقة: X" → winner,
  "غير مثمر" → `INFRUCTUEUX`, `AoStage` from filled columns). Each awarded lot → one `ENTREPRENEUR` project,
  stage "en attente de conclusion du contrat". Keep source = file + row for every value.
- Seed 3 users (one per role) from `.env`, not in code.
- Test: 20 AO references imported, AO 14/2026 lot 2 = Mobilia Sadok Jraya, 123 819,738 DT, `Approuvé`.

### Step 2 — RBAC + CRUD + audit · H0:55–1:25 · BE
- `require_role(...)` FastAPI dependency on every route; agents see only their tasks / assigned declarations.
- CRUD for AOs, projects, milestones (configurable per project; investor steps typed in, never copied from the
  entrepreneur template). `audit(user, action, entity, before, after)` on every write.
- Tests (acceptance 1, 2, 3): agent cannot publish a source (403), DG can create a task, two project types
  carry different fields.

### Step 3 — Declarations workflow + tasks · H1:25–2:00 · BE
- State machine with allowed transitions only; each transition stored (who, when, comment).
- Submitting never closes a milestone; only `APPROVED` does (acceptance 4–7).
- `ai-analysis`: LLM returns structured JSON `{constat, preuves[], references[], confiance, elements_manquants[],
  recommandation}` saved as a **draft** labelled `RECOMMANDATION_IA`; the agent edits and submits it.
  Send only the fields needed (no offer prices) — spec §XI confidentiality.

### Step 4 — Deadline engine + alerts + art. 50 · H2:00–2:30 · BE (pure Python, no LLM)
- `deadline_rules` already seeded in step 1 (`app/rules.py`, checked against the decree; see PROGRESS.md):
  art. 72 (20 days from complete file), art. 101 (8 / 15 days), art. 102 (15), art. 103 (30 / 45, 15),
  art. 104 (90 days from final acceptance, then 20 days), art. 51 / 58 (3 working days before opening),
  J120 offer validity (from the Excel), **15 working days evaluation = `INTERNE_AFI`, `active=false` until a DG
  note is attached and validated by SUPER_ADMIN**.
- `compute_alerts(today)`: T-5, T (no approved declaration), T+5 escalation; idempotent (unique key);
  submitted-but-not-verified does not stop the delay; extensions recompute and keep the old due date.
  Each alert stores `{project, step, owner, due, created_at, days_late, status, rule, calculation}`.
  Run at startup + `POST /alerts/recompute` (no scheduler needed for the demo).
- `threshold_check(nature, amount_ttc)`: the 4 art. 50 ranges; answer always "à vérifier sur la version
  consolidée"; also returns the competent commission (art. 50/51 commission d'achats spécifique vs
  ouverture / évaluation / contrôle).
- pytest: every art. 50 bound (200 000 / 500 000, 100 000 / 200 000, 100 000 / 300 000, 50 000 / 100 000),
  art. 104 90 + 20, working vs calendar days, T-5 created once, extension history (acceptance 8–10).
- Real check against the Excel: AO 11/2026 and 12/2026 "en évaluation depuis 89 / 75 jours" must show as late
  only against the *internal* 15-day rule, labelled internal.

### Step K — Legal knowledge base · H0:20–1:40 · KB lane (parallel)
- Decree 2014-1039: `pdftotext -enc UTF-8 data/Décret-…pdf` → split on `Art. N -` (drop the unrelated JORT
  items before "Décret n° 2014-1039"). Then marchespublics.gov.tn: decree 2018-416 + guides + FAQ
  (polite fetch like Dalila's `fetch_afi_site.py`); if blocked in 20 min, skip and list it as a limit.
- Chunk by article; metadata `{texte, article, version, date, rank, status, url}`. Reuse Dalila `build_index.py`
  (BM25 0.4 + e5 0.6). Also index the spec itself as `INTERNE_AFI` "document de cadrage".
- `search_legal(question)` tool returns passages + citation "Décret 2014-1039, art. 72 (version 2018-416)".
- `tests/questions.csv`: ~20 questions fr / ar / Tunisian (art. 50 bounds, commissions, art. 104, "15 jours").

### Step 5 — MAJED chat on real data · H2:30–3:05 · BE
- Reuse Dalila graph: language → topic guard → agent ⇄ tools → number guard → respond.
- Tools: `late_items`, `pending_declarations`, `pending_approvals`, `ao_status(ref)`, `project_progress(id)`,
  `missing_documents(declaration)`, `threshold_check`, `search_legal`, `portfolio_summary`.
- Prompt rules: every legal answer cites article + version; every fact labelled `VALIDE` / `DECLARE_NON_VALIDE` /
  `RECOMMANDATION_IA`; never says "approved/attributed" unless the DB says so; unknown → say so.

### FE track (parallel to steps 1–5)
- **F1 · H0:20–0:55** Login, role-based sidebar (`GET /me`), `lib/api.ts` + mocks from the contract,
  loading / empty / error states, ar RTL.
- **F2 · H0:55–1:45** Shared operational dashboard + DG view: KPI tiles (AOs per stage, late, pending
  declarations, open alerts), AO table (search, filter by stage / nature, pagination), task assignment form
  (agent, priority, deadline, entity), agents' task board.
- **F3 · H1:45–2:35** Project pages with two variants (Entrepreneur: market, winner, contract, work steps;
  Investisseur: investor, land, commitments, configurable steps) + milestone timeline + declaration form
  (attachments, status). Agent space: my tasks, declaration to verify, "Analyse IA" draft panel (orange
  "Recommandation IA — projet à valider" banner), report form. Super Admin queue: approve / reject / ask
  more info with a confirm dialog; KB sources list + Excel import + publish.
- **F4 · H2:35–3:05** Alerts centre (T-5 / T / T+5 filters, rule + calculation shown, link to the item) +
  chat page from Dalila's ChatPanel with label badges and source chips.
- **F5 · H3:05–3:30** Switch mocks off, integrate with BE, fix contract mismatches.

### Step 6 — Integration + end-to-end run · H3:05–3:30 · everyone
Demo path, real data:
1. Super Admin imports the Excel → 20 AOs, stages, awarded lots become Entrepreneur projects.
2. DG opens the dashboard → sees AO 11/2026 late on the internal 15-day evaluation rule (labelled internal),
   J120 offer validity alerts.
3. DG adds a milestone on the AO 14/2026 lot 2 project and assigns a verification task to the agent.
4. A declaration is submitted (internal AFI user) → agent runs "Analyse IA" → edits → sends to Super Admin.
5. Super Admin approves → milestone done → dashboard + chat show it as `VALIDE`.
6. Chat: "Quels appels d'offres sont en retard ?", "Un marché de travaux de 450 000 DT TTC peut-il passer en
   procédure simplifiée ?" (art. 50, cited), same question in Tunisian, "Quelles déclarations attendent
   l'approbation ?".
7. Create one Investisseur project live with its own steps (shows the two types differ).

### Step 7 — Freeze · H3:30–4:00
- pytest, `tsc`, lint, `npm run build`; run the 14 acceptance tests of the team doc, tick them in `PROGRESS.md`.
- `docs/livrables/`: limits page + what is pending AFI decisions (team doc §9, spec §XIV).
- Rehearse the demo path twice. No new features after H3:30.

## 3. Cut list (in this order if late)
1. Veille ONMP / HAICOP automatic watch (Annexe 1.3) → document as future work.
2. Penalty calculation (BF14), payment tracking (art. 101–103 rules stay in the table, no UI).
3. Arabic OCR of scanned legal texts.
4. Attachments upload → store file name + reference only.
5. Temporal version lookup (Annexe 3) → single consolidated version, flagged.
6. External actor portal → not built (team decision pending).

## 4. Risks
- Excel dates are mixed (serial numbers and text "25/05/2026 09:30", some `#NUM!`): the importer must keep the
  raw value and flag unparsable cells, never guess.
- "Remaining days" in the sheet are frozen at 16/11/2026; the engine recomputes from today.
- Contract amounts and winners are internal AFI data: repo private, send only needed fields to the LLM.
- Working days: Tunisian public holidays are not in the data → weekends only, flagged "jours fériés non paramétrés".
- OpenRouter budget: Dalila used ~$0.06 of $5; stay on Gemma 4 31B, 400 output tokens.
