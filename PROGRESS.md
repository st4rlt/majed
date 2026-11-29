# MAJED — progress

Plan: `docs/MAJED_PLAN_4H.md`. Contract: `docs/MAJED_contract.md`.

| Step | What | Status |
|---|---|---|
| 0 | Setup, Dalila skeleton, SQLite, contract | ✅ done |
| 1 | Data model + Excel import | ✅ done |
| 2 | RBAC routes + CRUD + audit | not started |
| 3 | Declarations workflow + tasks | not started |
| 4 | Deadline engine, alerts, art. 50 | not started |
| K | Legal knowledge base (decree + ONMP) | not started |
| 5 | MAJED chat on real data | not started |
| F1–F5 | Frontend | F0 shell done |
| 6–7 | Integration, demo, freeze | not started |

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

## Run
```
cd backend
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
.\.venv\Scripts\python -m pytest -q
cd ..\frontend
npm run dev     # http://localhost:3001
```
Set `SEED_SUPER_ADMIN`, `SEED_ADMIN_DG`, `SEED_AGENT_AFI` (`email:password:Name`) in `.env` for demo logins.
