# MAJED — progress

Plan: `docs/MAJED_PLAN_4H.md`. Contract: `docs/MAJED_contract.md`.

| Step | What | Status |
|---|---|---|
| 0 | Setup, Dalila skeleton, SQLite, contract | ✅ done |
| 1 | Data model + Excel import | not started |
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

## Run
```
cd backend
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
.\.venv\Scripts\python -m pytest -q
cd ..\frontend
npm run dev     # http://localhost:3001
```
Set `SEED_SUPER_ADMIN`, `SEED_ADMIN_DG`, `SEED_AGENT_AFI` (`email:password:Name`) in `.env` for demo logins.
