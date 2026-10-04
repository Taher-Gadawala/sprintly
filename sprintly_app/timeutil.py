"""
Single place for "what time/date is it" so the whole app agrees.

Rule: timestamps are STORED in UTC (that is what SQLite's datetime('now')
writes) and DISPLAYED / compared as Asia/Kuala_Lumpur calendar days.
Never call datetime.now() or date.today() directly anywhere else.
"""
from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

KL = ZoneInfo("Asia/Kuala_Lumpur")


def now_utc():
    return datetime.now(timezone.utc)


def today_kl():
    """Today's calendar date in Kuala Lumpur (what the user sees on a calendar)."""
    return datetime.now(KL).date()


def parse_db_utc(value):
    """'2026-10-01 08:13:40' (SQLite, UTC) -> timezone-aware datetime."""
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)


def kl_day_start_utc(d):
    """00:00:00 of a KL calendar date, as a UTC-aware datetime."""
    if isinstance(d, str):
        d = date.fromisoformat(d)
    return datetime.combine(d, time.min, tzinfo=KL).astimezone(timezone.utc)


def kl_day_end_utc(d):
    """23:59:59 of a KL calendar date, as a UTC-aware datetime."""
    if isinstance(d, str):
        d = date.fromisoformat(d)
    return datetime.combine(d, time.max, tzinfo=KL).astimezone(timezone.utc)


def is_overdue(task, today=None):
    """A task is overdue when it has a due date before today (KL) and is not completed."""
    due = task["expected_delivery_date"]
    return bool(due) and task["stage"] != "completed" and due < (today or today_kl()).isoformat()


def format_kl(value):
    """DB timestamp (UTC string) -> '2 Oct 2026, 14:05' in Kuala Lumpur. Used as the |kl template filter."""
    if not value:
        return "—"
    local = parse_db_utc(value).astimezone(KL)
    return f"{local.day} {local:%b %Y, %H:%M}"
