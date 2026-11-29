"""Today's date and day counting. Deterministic: no LLM ever computes a date (spec §XII, Annexe 2.5).

Working days = Monday to Friday. Tunisian public holidays are NOT in our data, so they are not skipped:
every result that uses working days says so ("jours fériés non paramétrés").
"""
from datetime import date, timedelta

from app.config import get_settings
from app.enums import DayUnit

HOLIDAYS_NOTE = "jours fériés non paramétrés"


def today() -> date:
    """Real date, unless MAJED_TODAY=YYYY-MM-DD is set (tests, or replaying the sheet date 2026-11-16)."""
    forced = get_settings().majed_today
    return date.fromisoformat(forced) if forced else date.today()


def add_days(start: date, days: int, unit: DayUnit) -> date:
    """start + days (negative = before). Calendar days, or Monday-Friday working days."""
    if unit == DayUnit.CALENDAR:
        return start + timedelta(days=days)
    step = 1 if days >= 0 else -1
    d, left = start, abs(days)
    while left:
        d += timedelta(days=step)
        if d.weekday() < 5:
            left -= 1
    return d


def days_between(a: date, b: date) -> int:
    """b - a in calendar days."""
    return (b - a).days
