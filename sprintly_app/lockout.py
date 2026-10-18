"""Login lockout (FS2101-319/320): 5 wrong passwords for one email within 15 minutes
blocks that email for 15 minutes. State lives in the database, so a server restart or a
second worker cannot be used to get around it.

Unknown emails are counted exactly like known ones, so the page never reveals which
accounts exist.
"""
from datetime import timedelta

import database as db
import timeutil

MAX_FAILURES = 5
WINDOW_MINUTES = 15
LOCK_MINUTES = 15
_FMT = "%Y-%m-%d %H:%M:%S"


def _key(email):
    return (email or "").strip().lower()[:254]


def _stamp(moment):
    return moment.strftime(_FMT)


def minutes_left(email):
    """0 if the email may try to log in, otherwise whole minutes (rounded up) until it may."""
    row = db.query("SELECT locked_until FROM login_attempts WHERE email=?", (_key(email),), one=True)
    if row is None or not row["locked_until"]:
        return 0
    remaining = (timeutil.parse_db_utc(row["locked_until"]) - timeutil.now_utc()).total_seconds()
    return 0 if remaining <= 0 else int(remaining // 60) + 1


def is_locked(email):
    return minutes_left(email) > 0


def record_failure(email):
    """Count one wrong password. Returns True if this failure locked the email."""
    key, now = _key(email), timeutil.now_utc()
    row = db.query("SELECT * FROM login_attempts WHERE email=?", (key,), one=True)
    fresh = row is None or (now - timeutil.parse_db_utc(row["window_start"])) > timedelta(minutes=WINDOW_MINUTES)
    failures = 1 if fresh else row["failures"] + 1
    window_start = _stamp(now) if fresh else row["window_start"]
    locked_until = _stamp(now + timedelta(minutes=LOCK_MINUTES)) if failures >= MAX_FAILURES else None
    db.execute(
        """INSERT INTO login_attempts (email, failures, window_start, locked_until) VALUES (?, ?, ?, ?)
           ON CONFLICT(email) DO UPDATE SET failures=excluded.failures, window_start=excluded.window_start,
                                           locked_until=excluded.locked_until""",
        (key, failures, window_start, locked_until),
    )
    # housekeeping: forget emails that have been quiet for a day so the table cannot grow forever
    db.execute("DELETE FROM login_attempts WHERE window_start < ? AND (locked_until IS NULL OR locked_until < ?)",
               (_stamp(now - timedelta(days=1)), _stamp(now)))
    return locked_until is not None


def clear(email):
    """A successful login wipes the count."""
    db.execute("DELETE FROM login_attempts WHERE email=?", (_key(email),))
