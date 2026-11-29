# MAJED — AFI Agentic Hackathon (use case 2)

AI assistant for AFI's public procurement: tender life cycle (decree 2014-1039), entrepreneur and investor
projects, declarations, verification and validation, deadlines and alerts, and a chat that answers from the
real data in French, Arabic and Tunisian.

- `docs/` — plan (`MAJED_PLAN_4H.md`), API contract (`MAJED_contract.md`), AFI spec, tender Excel
- `data/` — decree 2014-1039 (PDF); `data/majed.db` is the local SQLite database (not in Git)
- `backend/` — FastAPI + SQLite + LangGraph (see `CLAUDE.md`)
- `frontend/` — Next.js dashboards + chat

## Run
```
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
.\.venv\Scripts\python -m pytest -q
```
```
cd frontend
npm install
npm run dev        # http://localhost:3001
```

Rules: never commit `.env` or API keys. This repo must stay **private** (AFI data).
