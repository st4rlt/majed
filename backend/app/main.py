"""FastAPI app: auth, tenders + Excel import, projects + milestones, rules, KB sources, users, audit."""
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.auth import router as auth_router
from app.auth import seed_users
from app.config import get_settings
from app.db import create_all, new_session
from app import legal_search
from app.deadlines import compute_alerts
from app.routes_admin import router as admin_router
from app.routes_alerts import router as alerts_router
from app.routes_chat import router as chat_router
from app.routes_projects import router as projects_router
from app.routes_tenders import router as tenders_router
from app.routes_workflow import router as workflow_router
from app.rules import seed_rules

logging.basicConfig(level=logging.INFO)
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    create_all()
    seed_users()
    with new_session() as db:
        seed_rules(db)
        compute_alerts(db)  # no scheduler for the demo: at startup + POST /alerts/recompute
    legal_search.warm_up()  # load the e5 model + index in the background
    yield


app = FastAPI(title="MAJED", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_router)
app.include_router(tenders_router)
app.include_router(projects_router)
app.include_router(admin_router)
app.include_router(workflow_router)
app.include_router(alerts_router)
app.include_router(chat_router)


@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
    # Contract: errors are {"error": "..."} with the right HTTP code.
    return JSONResponse(status_code=exc.status_code, content={"error": str(exc.detail)})


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    fields = [".".join(str(p) for p in e["loc"][1:]) for e in exc.errors()]
    return JSONResponse(status_code=422, content={"error": "Requête invalide", "fields": fields})


@app.exception_handler(Exception)
async def any_error(_: Request, __: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={"error": "Erreur interne, réessayez plus tard."})


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
