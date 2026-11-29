"""Audit trail: every write calls audit() in the same transaction."""
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models import AuditLog


def audit(db: Session, user_id: Optional[int], action: str, entity_type: str,
          entity_id: Optional[int] = None, before: Any = None, after: Any = None) -> None:
    """Add one audit row (the caller commits). before/after must be JSON-serialisable."""
    payload = None if before is None and after is None else {"before": before, "after": after}
    db.add(AuditLog(user_id=user_id, action=action, entity_type=entity_type, entity_id=entity_id,
                    before_after=payload))
