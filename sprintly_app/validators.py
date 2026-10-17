"""
Input validation helpers shared by all routes.

Each parse_* function either returns a clean value or raises ValueError with a
message that is safe to show to the user via flash().
"""
import math
from datetime import date

import timeutil


def parse_hours(raw):
    """Hours for one time-log entry: finite, > 0, at most 24."""
    try:
        hours = float(raw)
    except (TypeError, ValueError):
        raise ValueError("Enter a valid number of hours.")
    if not math.isfinite(hours):                 # float("nan") and float("inf") parse fine!
        raise ValueError("Enter a valid number of hours.")
    if hours <= 0:
        raise ValueError("Hours must be greater than 0.")
    if hours > 24:
        raise ValueError("A single entry cannot be more than 24 hours.")
    return round(hours, 2)


def parse_estimate(raw):
    """A task's expected hours: a finite number from 0 up to (not including) 1000. Blank means 0."""
    text = (raw or "").strip() if isinstance(raw, str) or raw is None else str(raw)
    if text == "":
        return 0.0
    try:
        hours = float(text)
    except ValueError:
        raise ValueError("Expected hours must be a number between 0 and 1000.")
    if not math.isfinite(hours) or not 0 <= hours < 1000:
        raise ValueError("Expected hours must be a number between 0 and 1000.")
    return hours


def parse_date(raw):
    """'2026-10-05' -> date. Raises ValueError for blanks/garbage."""
    try:
        return date.fromisoformat((raw or "").strip())
    except ValueError:
        raise ValueError("Enter a valid date.")


def check_not_in_past(raw, label="Date", today=None):
    """Task due dates: today (Kuala Lumpur) or later. Returns the ISO date string."""
    day = parse_date(raw)
    if day < (today or timeutil.today_kl()):
        raise ValueError(f"{label} cannot be in the past.")
    return day.isoformat()


def check_after_today(raw, label="Date", today=None):
    """Sprint end dates: must be AFTER today (a sprint that ends today makes no sense)."""
    day = parse_date(raw)
    if day <= (today or timeutil.today_kl()):
        raise ValueError(f"{label} must be after today.")
    return day.isoformat()
