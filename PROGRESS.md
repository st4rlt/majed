# MAJED — progress

Plan: `docs/MAJED_PLAN_4H.md`. Contract: `docs/MAJED_contract.md`.

| Step | What | Status |
|---|---|---|
| 0 | Setup, Dalila skeleton, SQLite, contract | ✅ done |
| 1 | Data model + Excel import | ✅ done |
| 2 | RBAC routes + CRUD + audit | ✅ done |
| 3 | Declarations workflow + tasks | ✅ done |
| 4 | Deadline engine, alerts, art. 50 | ✅ done |
| K | Legal knowledge base (decree + ONMP) | ✅ done (2 ONMP PDFs need OCR, 2018-416 missing) |
| 5 | MAJED chat on real data | ✅ done |
| F1–F5 | Frontend + 3D bot | ✅ done (build OK; logged-in pages to check in the browser) |
| 6 | Integration, end-to-end demo run | ✅ done (KB to publish on the real DB) |
| 7 | Freeze | ✅ done (demo rehearsal with the team still to do) |

## Step 0 — done
- Git repo (`main`, local only, not pushed). `.gitignore`: `.env`, `data/*.db`, scanned PDFs, venv, node_modules.
- `CLAUDE.md` + `README.md` rewritten for MAJED.
- Backend (`backend/`): `app/config.py` (repo-root `.env`), `app/db.py` (SQLAlchemy on SQLite `data/majed.db`,
  foreign keys on), `app/enums.py` (all contract enums), `app/models.py` (`user`, `audit_log`), `app/audit.py`,
  `app/auth.py` (Dalila PBKDF2 + signed tokens, `current_user`, `require_role`, `PERMISSIONS` per role, demo
  accounts from `SEED_*` in `.env`), `app/main.py` (`/health`, `/auth/login`, `/me`, `{error}` bodies),
  `agent/language.py` (copied from Dalila: fr / ar / Tunisian + arabizi). 7 tests pass (in-memory SQLite).
- Frontend (`frontend/`): Next.js 16 shell from Dalila without the map (no Leaflet, no zone data): theme,
  Tajawal fonts, AFI logo + colour strip, UI kit (Button, Card, Badge, Input, States, Icons with MAJED icons),
  `lib/i18n.ts` (fr / ar, RTL), `lib/types.ts` (contract enums), `lib/api.ts` (token, `{error}` handling),
  home page with backend status. `tsc`, `lint`, `build` OK.
- `docs/MAJED_contract.md`: enums, declaration state machine, endpoints with roles, shapes, tables.

## Step 1 — done
- `app/models.py`: all tables of the contract (teammate ERD + `tender_lot`, `tender_event`, `deadline_rule`,
  `import_run`). Alerts unique per milestone + level + deadline.
- `app/excel_import.py` + `scripts/import_excel.py`: reads sheet `آجال الصفقات`, groups lot rows (أقساط) under
  their tender, keeps the source cell of every date, flags formula leftovers (1900 dates, `#NUM!`, `/`) instead
  of importing them, re-import updates in place (key = N° of the plan), audited, `import_run` row.
  Result on `docs/as .xlsx` (sheet dated **16/11/2026**): 38 plan lines (22 launched AO 01/2025–22/2026,
  16 not launched), 35 lots, 154 events, **15 ENTREPRENEUR projects** (one per awarded lot, status
  EN_ATTENTE_CONTRAT: no PDG signature date in the sheet yet). Stages: 11 ATTRIBUE, 2 INFRUCTUEUX (09, 13),
  2 EVALUATION (11, 12), 7 PUBLICATION (16–22). 3 warnings (15/2026 not in the annual plan; 21 and 22: "/").
- `market_kind` (TRAVAUX / ETUDES / FOURNITURES) only from a clear first word of the object; supervision
  missions ("مهمة") and services stay null, to be set by a user.
- `app/rules.py`: 16 deadline rules, each checked against the decree PDF (original 2014 text): art. 8
  (plan 30 days; **reference table: evaluation 60 days, CM opinion 20, approval/signature 10, for 120-day
  validity**), art. 53 (publicity ≥ 30 days, 15 if urgent), art. 58 (3 *working* days), art. 72 (20),
  art. 101 (8 works / 15 supplies), 102 (15), 103 (30 / 45, payment 15), 104 (90 + 20). J120 = CONTRACTUEL,
  J120-45 = INDICATIF, internal 15 working days = INTERNE_AFI **inactive**. Where the decree says only
  "jours", unit = calendar with a note for the legal admin to confirm.
- Spec vs decree: the spec gives art. 51 "3 working days" for the simplified-procedure commission; that is
  not in the 2014 text we have (probably 2018-416) → not added until that text is in the KB.
- 19 tests pass (12 on the real file: AO 14/2026 lot 2 = موبيليا الصادق جراية, 123 819,738 DT, Approuvé).
- Import: `cd backend; .\.venv\Scripts\python -X utf8 -m scripts.import_excel "..\docs\as .xlsx"`

## Step 2 — done
- Roles checked on the server on every route (`require_role`); reading needs a login (401 otherwise).
- `app/routes_tenders.py`: `GET /tenders` (stage / nature / q, paged), `GET /tenders/{id}` (lots with their
  project, events with source cell, milestones), `POST` / `PATCH /tenders` (SUPER_ADMIN, unique `plan_no` / `ref`),
  `POST /kb/import-excel` (SUPER_ADMIN, `.xlsx` only, max `MAX_UPLOAD_MB`, unreadable file → 422 without raw error).
- `app/routes_projects.py`: projects list / detail / create / update (SUPER_ADMIN + ADMIN_DG; ENTREPRENEUR needs
  `company`, INVESTISSEUR needs `investor`; investor steps are added by hand, not copied from works contracts),
  `POST /projects/{id}/milestones` (manual deadline, or rule + trigger date → deadline computed in Python,
  inactive rule refused), `POST /milestones/{id}/extend` (reason + dated document required, history kept).
- `app/routes_admin.py`: `GET /deadline-rules`, `POST /deadline-rules/{id}/activate` (INTERNE_AFI only, needs DG
  note ref + date), KB sources (create = DRAFT, publish = SUPER_ADMIN, replaced version → MODIFIE), `GET /users`
  (SUPER_ADMIN, ADMIN_DG), `GET /audit` (SUPER_ADMIN).
- `app/clock.py`: `today()` (`MAJED_TODAY` to replay a date), `add_days` (calendar or Mon–Fri working days; every
  working-day result says "jours fériés non paramétrés"). `app/serializers.py`: contract shapes; each milestone
  carries a readable `calculation` (e.g. `2026-11-02 + 20 jours calendaires = 2026-11-22 — art. 72`).
- Every write is audited with before / after. Rules are seeded at startup.
- 30 tests pass (11 new: 403 per role, import route on the real file, CRUD, working days, inactive rule,
  extension, days late, KB publish).
- Live check: server starts, `/health` OK, `/tenders` without token → 401. Logged-in routes are covered by tests
  only: no `SEED_*` demo accounts in `.env` yet.

## Step 3 — done
- `app/routes_workflow.py`: tasks (DG assigns to an AFI agent; agent sees and updates only their own) and the
  declaration state machine of the contract; any other move → 409. Each move is an audit row
  `declaration.<action>` with from / to / comment; `GET /declarations/{id}` returns it as `history[]`.
- Controls: submitting or verifying never closes a milestone, only `APPROVE` does (and closes its open alerts);
  one running declaration per milestone; the submitter can't verify their own declaration; a Super Admin can't
  decide on their own declaration; reject / more-info need a reason; agents can't see other agents'
  declarations (404); `complement` (by the submitter) brings a declaration back to `SUBMITTED`.
- `agent/llm.py` (Dalila client, OpenRouter) + `agent/analysis.py`: AI pre-analysis saved as an `ai_analysis`
  draft labelled `RECOMMANDATION_IA`, never changes a status. Sends only project type / title, milestone,
  deadline, rule, description and attachment names (no amounts, no prices). Declaration text fenced as data.
  Confidence capped at 0.7 (the AI sees file names, not content). LLM error → 503 with a clean message.
- Real call to `google/gemma-4-31b-it` checked: valid JSON, and an injected "approve directly" line in the
  declaration was ignored.
- 40 tests pass (10 new: happy path with full history, illegal moves, roles, visibility, more-info loop,
  self-approval, alerts closed on approval, AI draft, AI failure, task ownership).

## Step 4 — done
- `app/deadlines.py` (plain Python): builds tender milestones from the sheet dates (art. 8 evaluation 60 days
  for 120-day validity, internal 15 working days only once activated, J120, J120 - 45), then alerts
  T-5 / T / T+5 (5 calendar days), unique per milestone + level + deadline, idempotent. A submitted declaration
  does not stop the delay; only DONE does. Extension → old alerts closed (kept), new ones on the new date.
  Each alert carries a readable calculation, the rule title, category label, article and version.
- `app/thresholds.py`: art. 50 ranges read from the PDF (bounds included, to confirm), competent commission
  (art. 51 commission d'achats vs AO commissions), warning "version consolidée" every time.
- `app/routes_alerts.py`: `GET /alerts`, `POST /alerts/recompute`, `PATCH /alerts/{id}` (cannot close a live
  delay by hand), `POST /tools/threshold-check`, `GET /dashboard/summary`.
- **Real sheet at 16/11/2026:** AO 11/2026 and 12/2026 (89 / 75 days in evaluation) are 29 / 15 days past the
  art. 8 reference of 60 days → alerts labelled "délai maximum de référence, art. 8". The internal 15 working
  days gives no alert until the DG note is validated; after activation both show late against it (labelled
  "délai interne AFI", with the note reference). J120-45 reminders are shown as reminders, not as delays.
  ⚠️ Plan said "late only against the internal rule": the 60-day art. 8 reference is also passed, so it is
  shown; the frontend should show the category label next to every alert.
- 54 tests pass (14 new: every art. 50 bound, commissions, working vs calendar, art. 104 90 + 20, levels,
  T-5 once, escalation with a submitted declaration, extension history, real-sheet check, dashboard).

## Step K — done
- `app/legal_import.py`: decree PDF → **194 articles** (one `legal_doc` each: `REGLEMENTAIRE`, status
  `NON_CONFIRME` because it is the original text without 2018-416, version "texte initial, JORT n° 22 du
  18/03/2014", file + page). Only the decree is kept (other JORT items dropped); article heads accepted only in
  order (handles "Art. 3. -" and "Art. 52 Les…"). AFI spec `.doc` → 15 sections (`INTERNE_AFI`, "document de
  cadrage, non réglementaire").
- Imported texts are **DRAFT** unless a SUPER_ADMIN publishes them: `scripts/build_kb.py --by <email>`
  (audited). Only PUBLISHED rows are indexed, so a draft is never cited.
- `app/legal_search.py`: Dalila hybrid search (BM25 0.4 + e5 0.6), article boost when the question names it
  ("article 72", "الفصل 72"), small boost by source rank (decree > ONMP > internal), synonyms ("seuil" →
  "valeur estimée de la commande"), one passage per article, `[]` when nothing is relevant. Every hit carries
  its citation (title, article, version, rank, status). Routes `GET /kb/search`, `GET /kb/articles/{n}`,
  `POST /kb/reindex`; reindex runs after each publish.
- `tests/questions.csv`: questions fr / ar / Tunisian with the expected article or guide (ar / tn decree
  questions through the French query the chat will send).
- **ONMP guides** (`data/ONMP/`, PDFs downloaded by hand from marchespublics.gov.tn because the site's HTTPS
  certificate is expired; folder gitignored, 31 MB): 6 loaded as `DOCTRINE_ONMP`, one source per guide, cited by
  page ("…, p. 14 — HAICOP, mai 2015 — document d'orientation, non réglementaire"): HAICOP guide général
  (juin 2016), guide travaux (juin 2016), guide TUNEPS (mai 2015), guide d'accès des PME (déc. 2016) — all in
  Arabic —, stratégie de management des risques (2019, rév. 2022) and the OECD report on SME access (2019,
  labelled "opinions de l'OCDE"). Arabic presentation forms normalised (NFKC), direction marks removed,
  tables of contents not indexed.
- **Not loaded (need OCR, no OCR tool installed):** `Guide_de_fournitures_arabe.pdf` and
  `guide-de-management-des-risques-dans-les-marchés-publics.pdf` — their fonts carry no usable text; the import
  detects it (share of common fr / ar words) and lists them instead of indexing garbage.
- **Still missing:** decree 2018-416 / consolidated text and the ONMP FAQ. Until a SUPER_ADMIN adds them
  (`POST /kb/sources`, DRAFT → publish), legal answers must say "texte initial, version consolidée à vérifier".
  The guides date from 2015–2016, before 2018-416: same warning.
- Eval now 26 questions (6 on the guides, ar / fr / tn): 26/26 in the top 3. 59 tests pass.
- Real DB: `python -X utf8 -m scripts.build_kb` loaded 194 articles + 15 spec sections + 6 guides as drafts; index empty until published with
  `--by` (no SUPER_ADMIN account in `.env` yet).

## Step 5 — done
- `agent/graph.py` (Dalila pattern): topic_guard → agent ⇄ tools (≤ 4 rounds) → number_guard (one retry, then a
  fixed fallback). After the graph, plain code adds labels (from tool results / "Recommandation IA :"), sources,
  a citation line when a legal tool was used but no article / page is quoted, and the "version consolidée"
  warning whenever the 2014 decree text was used.
- `agent/tools.py`: 11 read-only tools on the real DB and the legal index; deadlines, delays and art. 50 come
  from `app.deadlines` / `app.thresholds`, never from the LLM. An AFI agent sees only their own declarations.
  Tools never raise (error code to the agent) and run one at a time on the DB (lock: parallel tool calls).
- `agent/prompts.py`: short system prompt (rules 1–9), fixed refusal / fallback / warning texts in fr / ar / tn / en.
- `POST /chat` (SSE `token` then `final`), every answer saved in `chat_log`. No raw error reaches the user.
- Smoke run with the real Gemma 4 on the imported sheet: late tenders → AO 11/2026 (29 days) and AO 12/2026
  (15 days) against art. 8, labelled VALIDE; 450 000 DT works → eligible, art. 50 cited + version warning;
  Tunisian question answered in Tunisian; "15 jours légal ?" → internal AFI delay, inactive (not legal).
- 11 chat tests with a scripted fake LLM (no network). 70 tests pass.

## F1–F5 — done (frontend)
- No mocks: every page calls the real API (`lib/api.ts`, `lib/useApi.ts`); contract shapes in `lib/shapes.ts`;
  fr / ar labels for all enums in `lib/labels.ts` (RTL kept). Errors shown as short messages, never raw.
- F1: `/login`, session store (`lib/auth.ts`, 401 → back to login), logged-in shell with a sidebar by role
  (`components/layout/AppShell.tsx`; the server still checks every role).
- F2: `/dashboard` (KPIs, AOs per stage, most urgent alerts; DG: task form + agents' board; SA: approval
  queue; agent: my tasks + my declarations), `/tenders` (search, stage / nature filters, pages),
  `/tenders/[id]` (lots, events with source cell, computed milestones).
- F3: `/projects` (Entrepreneur / Investisseur tabs, create), `/projects/[id]` (two variants, milestone
  timeline with rule category + article + computation, add a step by rule, extend with reason + document,
  declare a step), `/declarations` and `/declarations/[id]` (state-machine buttons per role, AI draft with
  the orange "Recommandation IA — projet à valider" banner, agent report, SA decision with confirm dialog,
  publish, complement, history), `/tasks`.
- F4: `/alerts` (T-5 / T / T+5, category, status, rule + computation, link), `/knowledge` (legal search,
  sources + publish, deadline rules + activation with DG note, art. 50 tool, Excel import), `/audit` (SA),
  `/chat` + chat drawer (label badges, source chips, Markdown without HTML, SSE stream, stop).
- 3D bot (`components/bot/`, three.js, original design in AFI colours): head, eyes and body follow the mouse
  anywhere on the page; moods driven by the app (listening while typing, thinking with orbiting dots while
  waiting, mouth moving while the answer streams, happy / sad after the answer, hands over the eyes on the
  password field); click = jump + spin + wave; looks around when the mouse is idle. Floating bot on every page
  opens the chat drawer; "Suivre la souris" makes it glide after the cursor (spring, leans into the movement,
  never blocks clicks, Esc to stop, remembered). Reduced motion respected; pauses off-screen; no-WebGL badge.
- `tsc`, `lint`, `next build` OK. `.claude/launch.json`: `majed-api` (8010) + `majed-web` (3010).

## Step 6 — done (integration + demo path)
- `tests/test_e2e_demo.py`: the demo path over the HTTP API on the real sheet, one account per role (+ a second
  agent who declares): import (16/11/2026 sheet, 15 projects) → DG dashboard: AO 11/2026 late on the art. 8
  reference (REGLEMENTAIRE), J120 reminders INDICATIF never "late", internal 15-day rule absent until the Super
  Admin activates it with a DG note (then labelled INTERNE_AFI, working days) → milestone on the AO 14/2026
  lot 2 project → declaration (stays OPEN) → DG assigns → agent: review, AI draft (moves nothing, confidence
  ≤ 0.7), report, send → DG cannot decide (403) → Super Admin approves → milestone DONE, chat tools show VALIDE,
  nothing pending → chat questions routed to the right tools → Investisseur project with its own steps →
  audit rows. 71 tests pass.
- Real model on a copy of the real DB (`scripts/demo_chat.py`, never writes `data/majed.db`):
  late AOs → AO 11/2026 (42 d) and AO 12/2026 (28 d) late against art. 8, VALIDE; 450 000 DT works → eligible,
  art. 50 + version warning; same question in Tunisian → answered in Tunisian; pending approvals → none;
  commission opinion delay → 20 days, art. 72 / 104 (+ art. 168); "15 jours légal ?" → internal AFI, inactive.
- Browser (Super Admin, real DB): hub, tenders, AO 11/2026 detail, project, alerts render the real data.
  Next 16 instant-navigation dev warnings switched to opt-in (`experimental.instantInsights`: the logged-in
  pages load their data in the browser by design).
- Deviation from the plan, kept on purpose: the plan says the dashboard shows AO 11/2026 late "on the internal
  15-day rule"; that rule stays inactive until a DG note is validated (hard rule), so the demo shows the art. 8
  reference first, then the Super Admin activates the internal rule live.
- Still to do before the demo (human decisions): on the real DB the 215 legal texts are DRAFT, so the chat has no
  legal passage there. The Super Admin publishes them: `python -X utf8 -m scripts.build_kb --by <super admin e-mail>`.

## Purchase guide in the chat — done ("i want to buy 50 pc")
- `backend/app/purchase.py` (plain code, spec § V phases 1–3, BF04/BF05):
  - Nature from keywords (fr/en/ar/tn), shown as "to confirm".
  - TTC total = quantity × unit price, computed by code. The price is never guessed: with no amount it lists
    what is missing, plus the art. 5 / 50 thresholds.
  - Procedure: consultation (art. 5), simplified procedure with the commission d'achats spécifique (art. 50–51),
    or appel d'offres (art. 41–42, notice ≥ 30 days, art. 53).
  - Steps: plan (art. 8), cahier des charges (art. 29), lots (art. 16), stages (art. 52).
  - Fractionnement warning (art. 9), plus the AFI plan lines of the same nature.
  - Labelled RECOMMANDATION_IA.
- Chat:
  - New `purchase_guide` tool; citation "Décret 2014-1039, art. 5, 9 et 50 à 53" with the version warning.
  - Prompt rule 9.
  - Purchase words added to topic_guard.
- Tests: `tests/test_purchase.py` covers classification, no amount, procedure at the bounds and the chat wiring.
  Real model: `python -X utf8 -m scripts.demo_chat --purchase`.

## Fix — user switch and RBAC in the UI — done
- Problem: after logout and login as another user, the chat (one shared store) kept the previous user's
  conversation; another tab changing the token left the old user on screen; every role saw almost the same
  menu and hub.
- Fix:
  - The chat is cleared when the user changes, and pages are rebuilt per user (keyed by user id).
  - A token change in another tab reloads this tab.
  - Tasks are hidden for the Super Admin; a page a role cannot open shows "Page non autorisée pour votre rôle".
  - The hub is ordered by role: the Super Admin sees approvals first, the DG the overview and tasks, the agent
    their own tasks and declarations.
- Server: already checked every write; `test_role_matrix_each_user_gets_their_own_rights` checks it per role.
- Browser check on a DB copy with test passwords (real DB untouched): Super Admin → agent → DG, chat emptied,
  role tiles, /audit refused for the agent and the DG, cross-tab reload.

## Pages by role — done (one dashboard and menu per role)
- Matrix ("Pages by role" in `docs/MAJED_contract.md`): Super Admin = decisions + administration, DG = steering,
  agent = own work.
- Server:
  - Super Admin and DG only: tenders, portfolio summary, deadline rules.
  - Super Admin only: legal base routes (sources, search, articles).
  - DG and agent only: tasks.
  - The agent gets project alerts only.
- Chat: the agent is not offered (and cannot run) the tender / portfolio tools; `late_items` gives them project
  alerts only and `purchase_guide` no AFI plan lines. The chat still answers legal questions for everyone.
- Frontend:
  - `NAV` has `roles` (who may open a page) and `menu` (who sees it).
  - Three dashboards: "Décisions et administration" (Super Admin), "Pilotage" (DG), "Mon travail" (agent).
  - The hub is limited to each role's menu.
  - `/knowledge?tab=` opens a tab.
- Tests: `tests/test_roles.py` (page data per role, agent alerts, chat tools); older tests read as the right role.
- Browser check on a DB copy: each role sees its own dashboard and menu; refused pages show the refusal.

## Step 7 — Freeze — done
- Checks: pytest 91 passed; `tsc` OK; `eslint` OK; `npm run build` OK (17 routes).
- Limits page and decisions pending AFI: `docs/livrables/limites.md` (team doc § 9, spec § XIV).
- Team doc acceptance tests (§ 8):

| # | Scenario | Test |
|---|---|---|
| 1 | An agent cannot change a law or publish an official update | ✅ `test_routes::test_agent_forbidden_on_admin_writes`, `test_auth::test_agent_cannot_publish_or_decide` |
| 2 | The DG assigns a task to an agent | ✅ `test_workflow::test_roles_and_assignment`, `test_e2e_demo` |
| 3 | Entrepreneur and Investisseur projects have distinct types and data | ✅ `test_routes::test_dg_creates_investor_project_with_milestones`, `test_e2e_demo` |
| 4 | A declaration is linked to a project and a step | ✅ `test_workflow::test_full_happy_path` |
| 5 | The agent verifies a declaration and writes a report | ✅ `test_workflow::test_full_happy_path`, `test_e2e_demo` |
| 6 | The Super Admin approves, rejects or asks for more | ✅ `test_workflow::test_more_info_loop_and_reject_needs_reason` |
| 7 | A non-approved declaration is not shown as officially validated | ✅ `test_e2e_demo` (milestone stays OPEN), `test_chat::test_agent_sees_only_own_declarations` (DECLARE_NON_VALIDE) |
| 8 | A T-5 alert is created only once | ✅ `test_deadlines::test_t_minus_5_created_once` |
| 9 | A T+5 alert is visible to the authorised users concerned | ✅ `test_acceptance::test_9_t_plus_5_visible_to_authorised_users` |
| 10 | A deadline extension is kept in history and used | ✅ `test_deadlines::test_extension_keeps_history_and_recomputes` |
| 11 | MAJED answers project questions from the stored data | ✅ `test_chat::test_tender_answer_from_tool_is_labelled`, `test_e2e_demo` (project_status) |
| 12 | MAJED tells validated from pending information | ✅ `test_chat` (VALIDE / DECLARE_NON_VALIDE labels) |
| 13 | Analysing a missing document gives sources and names unknown fields | ✅ `test_acceptance::test_13_missing_document_analysis_gives_sources_and_unknowns` |
| 14 | Sensitive actions appear in the audit history | ✅ `test_routes::test_tender_create_update_audited`, `test_e2e_demo` |

- Still to do by the team: rehearse the demo path twice; the Super Admin publishes the legal texts on the real
  DB; set `AUTH_SECRET` in `.env` so sessions survive an API restart.

## Run
```
cd backend
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8010
.\.venv\Scripts\python -m pytest -q
cd ..\frontend
npm run dev     # http://localhost:3010
```
Legal KB: `.\.venv\Scripts\python -X utf8 -m scripts.build_kb --by <super admin e-mail>` (needs pdftotext + antiword).
Set `SEED_SUPER_ADMIN`, `SEED_ADMIN_DG`, `SEED_AGENT_AFI` (`email:password:Name`) in `.env` for demo logins.
