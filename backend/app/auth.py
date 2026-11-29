"""Login + roles (stdlib PBKDF2 + HMAC-signed tokens, taken from Dalila).

Endpoints:
  POST /auth/login {email, password} -> {token, user}
  GET  /me                            -> {id, name, email, role, permissions[]}

Use in routes:
  user: User = Depends(current_user)
  user: User = Depends(require_role(Role.SUPER_ADMIN))
"""
import base64
import hashlib
import hmac
import logging
import secrets
import time
from collections.abc import Callable
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import audit
from app.config import get_settings
from app.db import get_db, new_session
from app.enums import Role
from app.models import User

log = logging.getLogger(__name__)
router = APIRouter()

TOKEN_DAYS = 7
PBKDF2_ROUNDS = 200_000

# What each role may do. The frontend uses this list to show menus; the server checks roles on each route.
PERMISSIONS: dict[Role, list[str]] = {
    Role.SUPER_ADMIN: [
        "kb.manage", "kb.publish", "tender.manage", "excel.import", "rule.validate",
        "declaration.decide", "project.read", "project.manage", "alert.read", "audit.read", "user.manage",
    ],
    Role.ADMIN_DG: [
        "task.assign", "task.read_all", "project.read", "project.manage", "milestone.manage",
        "declaration.read", "alert.read", "report.read", "dashboard.read",
    ],
    Role.AGENT_AFI: [
        "task.read_own", "task.update_own", "declaration.submit", "declaration.verify",
        "ai.analyse", "project.read", "alert.read",
    ],
}

# Who may open what (same matrix as the frontend menu, docs/MAJED_contract.md "Pages by role"):
# Super Admin = decisions + administration, DG = steering, agent = own work (tasks, declarations, projects).
MANAGERS = (Role.SUPER_ADMIN, Role.ADMIN_DG)
TASK_ROLES = (Role.ADMIN_DG, Role.AGENT_AFI)

# ---------- passwords and tokens ----------

_runtime_secret = secrets.token_hex(32)


def _secret() -> bytes:
    return (get_settings().auth_secret or _runtime_secret).encode()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), PBKDF2_ROUNDS).hex()
    return f"pbkdf2${PBKDF2_ROUNDS}${salt}${digest}"


def check_password(password: str, stored: str) -> bool:
    try:
        _, rounds, salt, digest = stored.split("$")
        new = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(rounds)).hex()
        return hmac.compare_digest(new, digest)
    except ValueError:
        return False


def make_token(user_id: int) -> str:
    payload = f"{user_id}.{int(time.time()) + TOKEN_DAYS * 86400}"
    sig = hmac.new(_secret(), payload.encode(), hashlib.sha256).digest()
    return f"{payload}.{base64.urlsafe_b64encode(sig).decode().rstrip('=')}"


def read_token(token: str) -> Optional[int]:
    try:
        uid, exp, sig = token.split(".")
        good = base64.urlsafe_b64encode(
            hmac.new(_secret(), f"{uid}.{exp}".encode(), hashlib.sha256).digest()).decode().rstrip("=")
        if not hmac.compare_digest(good, sig) or int(exp) < time.time():
            return None
        return int(uid)
    except ValueError:
        return None


# ---------- dependencies ----------


def current_user(authorization: Optional[str] = Header(default=None), db: Session = Depends(get_db)) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Connexion requise")
    uid = read_token(authorization[7:].strip())
    user = db.get(User, uid) if uid is not None else None
    if not user or not user.active:
        raise HTTPException(status_code=401, detail="Session expirée, reconnectez-vous")
    return user


def require_role(*roles: Role) -> Callable[..., User]:
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Action non autorisée pour votre rôle")
        return user

    return dep


def user_out(user: User) -> dict:
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role.value,
            "permissions": PERMISSIONS[user.role]}


# ---------- routes ----------


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=160)
    password: str = Field(min_length=1, max_length=128)


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)) -> dict:
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if not user or not user.active or not check_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="E-mail ou mot de passe incorrect")
    audit(db, user.id, "user.login", "user", user.id)
    db.commit()
    return {"token": make_token(user.id), "user": user_out(user)}


@router.get("/me")
def me(user: User = Depends(current_user)) -> dict:
    return user_out(user)


# ---------- demo accounts ----------


def seed_users() -> None:
    """Create the demo accounts from .env (SEED_SUPER_ADMIN=email:password:Name ...) if missing."""
    s = get_settings()
    wanted = {Role.SUPER_ADMIN: s.seed_super_admin, Role.ADMIN_DG: s.seed_admin_dg, Role.AGENT_AFI: s.seed_agent_afi}
    with new_session() as db:
        for role, spec in wanted.items():
            if not spec:
                continue
            parts = spec.split(":", 2)
            if len(parts) != 3:
                log.warning("SEED_%s must be email:password:Name", role.value)
                continue
            email, password, name = parts[0].strip().lower(), parts[1], parts[2].strip()
            if db.scalar(select(User).where(User.email == email)):
                continue
            db.add(User(email=email, name=name, role=role, password_hash=hash_password(password)))
            audit(db, None, "user.seed", "user", None, after={"email": email, "role": role.value})
        db.commit()
