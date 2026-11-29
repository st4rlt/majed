"""SQLAlchemy engine + session on a SQLite file (no server). Tables are created at startup."""
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings


class Base(DeclarativeBase):
    pass


@lru_cache
def engine() -> Engine:
    url = get_settings().db_url
    kwargs: dict = {"connect_args": {"check_same_thread": False}}
    if url == "sqlite://":  # in-memory (tests): one shared connection
        kwargs["poolclass"] = StaticPool
    eng = create_engine(url, **kwargs)

    @event.listens_for(eng, "connect")
    def _fk_on(dbapi_conn, _) -> None:  # SQLite ignores foreign keys unless asked
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    return eng


@lru_cache
def _session_factory() -> sessionmaker:
    return sessionmaker(bind=engine(), expire_on_commit=False)


def new_session() -> Session:
    return _session_factory()()


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request."""
    db = new_session()
    try:
        yield db
    finally:
        db.close()


def create_all() -> None:
    from app import models  # noqa: F401  (registers the tables)

    Base.metadata.create_all(engine())
