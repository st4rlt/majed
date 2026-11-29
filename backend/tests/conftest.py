"""Tests run on an in-memory SQLite database (never touch data/majed.db)."""
import os

os.environ["DB_PATH"] = ":memory:"  # before app.config is imported
import tempfile  # noqa: E402

os.environ["INDEX_DIR"] = tempfile.mkdtemp(prefix="majed-index-")  # never touch the real search_index/
for _k in ("SEED_SUPER_ADMIN", "SEED_ADMIN_DG", "SEED_AGENT_AFI"):
    os.environ[_k] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.auth import hash_password, make_token  # noqa: E402
from app.db import Base, create_all, engine, new_session  # noqa: E402
from app.enums import Role  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402

PASSWORD = "test-password-1"


@pytest.fixture()
def client() -> TestClient:
    create_all()
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(engine())


@pytest.fixture()
def users(client: TestClient) -> dict[Role, dict]:
    """One user per role: {role: {"id", "email", "headers"}}."""
    out = {}
    with new_session() as db:
        for role in Role:
            u = User(email=f"{role.value.lower()}@test.tn", name=role.value.title(), role=role,
                     password_hash=hash_password(PASSWORD))
            db.add(u)
            db.flush()
            out[role] = {"id": u.id, "email": u.email, "headers": {"Authorization": f"Bearer {make_token(u.id)}"}}
        db.commit()
    return out
