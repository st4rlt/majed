"""Login, /me, role checks, audit of logins."""
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth import PERMISSIONS, require_role
from app.db import new_session
from app.enums import Role
from app.main import app
from app.models import AuditLog, User
from tests.conftest import PASSWORD


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_login_ok_and_me(client: TestClient, users: dict) -> None:
    r = client.post("/auth/login", json={"email": "ADMIN_DG@test.tn", "password": PASSWORD})
    assert r.status_code == 200
    body = r.json()
    assert body["user"]["role"] == "ADMIN_DG"
    me = client.get("/me", headers={"Authorization": f"Bearer {body['token']}"}).json()
    assert me["role"] == "ADMIN_DG" and "task.assign" in me["permissions"]


def test_login_bad_password(client: TestClient, users: dict) -> None:
    r = client.post("/auth/login", json={"email": "admin_dg@test.tn", "password": "wrong"})
    assert r.status_code == 401 and "error" in r.json()


def test_me_needs_token(client: TestClient) -> None:
    assert client.get("/me").status_code == 401
    assert client.get("/me", headers={"Authorization": "Bearer 1.999.bad"}).status_code == 401


def test_login_is_audited(client: TestClient, users: dict) -> None:
    client.post("/auth/login", json={"email": "agent_afi@test.tn", "password": PASSWORD})
    with new_session() as db:
        assert db.scalar(select(AuditLog).where(AuditLog.action == "user.login")) is not None


def test_require_role_blocks_other_roles(client: TestClient, users: dict) -> None:
    @app.get("/_test/super-only")
    def _only(user: User = Depends(require_role(Role.SUPER_ADMIN))) -> dict:
        return {"ok": True}

    try:
        assert client.get("/_test/super-only", headers=users[Role.SUPER_ADMIN]["headers"]).status_code == 200
        r = client.get("/_test/super-only", headers=users[Role.AGENT_AFI]["headers"])
        assert r.status_code == 403 and r.json()["error"]
        assert client.get("/_test/super-only", headers=users[Role.ADMIN_DG]["headers"]).status_code == 403
    finally:
        app.router.routes = [rt for rt in app.router.routes if getattr(rt, "path", "") != "/_test/super-only"]


def test_agent_cannot_publish_or_decide() -> None:
    # Acceptance test 1 (permissions side): an AFI agent never gets publish / decide rights.
    agent = PERMISSIONS[Role.AGENT_AFI]
    assert "kb.publish" not in agent and "declaration.decide" not in agent and "rule.validate" not in agent
    assert "task.assign" not in agent
    assert "declaration.decide" in PERMISSIONS[Role.SUPER_ADMIN]
