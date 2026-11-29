"""Small helpers shared by the routers: paging, 404, JSON snapshots for the audit log."""
from datetime import date, datetime
from enum import Enum
from typing import Any, Optional, TypeVar

from fastapi import HTTPException, Query
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.db import Base

M = TypeVar("M", bound=Base)


class Paging:
    def __init__(self, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=200)) -> None:
        self.page, self.page_size = page, page_size


def paginate(db: Session, stmt: Select, paging: Paging, out: Any) -> dict:
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.scalars(stmt.offset((paging.page - 1) * paging.page_size).limit(paging.page_size)).all()
    return {"items": [out(r) for r in rows], "total": total, "page": paging.page, "page_size": paging.page_size}


def get_or_404(db: Session, model: type[M], id_: int, what: str) -> M:
    obj = db.get(model, id_)
    if obj is None:
        raise HTTPException(status_code=404, detail=f"{what} introuvable")
    return obj


def jsonable(v: Any) -> Any:
    if isinstance(v, Enum):
        return v.value
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


def snapshot(obj: Any, fields: list[str]) -> dict[str, Any]:
    """Values of some fields, JSON-ready, for audit before/after."""
    return {f: jsonable(getattr(obj, f)) for f in fields}


def iso(v: Optional[date | datetime]) -> Optional[str]:
    return v.isoformat() if v else None
