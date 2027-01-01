"""Timezone-aware date/time helpers (Asia/Kolkata)."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> datetime:
    """Return current timezone-aware datetime in Asia/Kolkata."""
    return datetime.now(IST)


def today_ist() -> date:
    """Return current calendar date in Asia/Kolkata."""
    return now_ist().date()
