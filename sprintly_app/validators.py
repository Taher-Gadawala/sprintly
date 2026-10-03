"""
Input validation helpers shared by all routes.

Each parse_* function either returns a clean value or raises ValueError with a
message that is safe to show to the user via flash().
"""
import math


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
