"""Forgot-password links (FS2101-315): hashed, one-time, valid for 1 hour."""
import hashlib
import secrets
from datetime import timedelta

import database as db
import timeutil

RESET_MINUTES = 60
MAX_REQUESTS_PER_HOUR = 3
_FMT = "%Y-%m-%d %H:%M:%S"


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _stamp(moment):
    return moment.strftime(_FMT)


def too_many_requests(email):
    """True if this address already asked MAX_REQUESTS_PER_HOUR times in the last hour (known or unknown address)."""
    since = _stamp(timeutil.now_utc() - timedelta(hours=1))
    row = db.query("SELECT COUNT(*) AS n FROM password_reset_requests WHERE email=? AND requested_at>?", (email, since), one=True)
    return row["n"] >= MAX_REQUESTS_PER_HOUR


def record_request(email):
    now = timeutil.now_utc()
    db.execute("INSERT INTO password_reset_requests (email, requested_at) VALUES (?, ?)", (email, _stamp(now)))
    db.execute("DELETE FROM password_reset_requests WHERE requested_at < ?", (_stamp(now - timedelta(days=1)),))


def create(user_id):
    """New link for this person. Any older unused link stops working. Returns the raw token (shown once, in the email)."""
    token = secrets.token_urlsafe(32)
    now = timeutil.now_utc()
    db.execute("UPDATE password_resets SET used_at=? WHERE user_id=? AND used_at IS NULL", (_stamp(now), user_id))
    db.execute(
        "INSERT INTO password_resets (user_id, token_hash, expires_at) VALUES (?, ?, ?)",
        (user_id, _hash(token), _stamp(now + timedelta(minutes=RESET_MINUTES))),
    )
    return token


def find_valid(token):
    """The (reset row, user row) for a link that is unused, unexpired and belongs to an ACTIVE account, else None."""
    row = db.query("SELECT * FROM password_resets WHERE token_hash=?", (_hash(token or ""),), one=True)
    if row is None or row["used_at"] or timeutil.parse_db_utc(row["expires_at"]) < timeutil.now_utc():
        return None
    user = db.query("SELECT * FROM users WHERE id=? AND status='active'", (row["user_id"],), one=True)
    return (row, user) if user else None


def finish(reset_row):
    """Use up the link (and any other open link of the same person)."""
    db.execute("UPDATE password_resets SET used_at=? WHERE user_id=? AND used_at IS NULL",
               (_stamp(timeutil.now_utc()), reset_row["user_id"]))
