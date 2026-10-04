"""One-time invite links. Only a SHA-256 hash of the token is stored, so a
leaked database does not leak working links."""
import hashlib
import secrets
from datetime import timedelta

import database as db
import timeutil

INVITE_HOURS = 48
UNUSABLE_PASSWORD = "!"          # never matches any password (see check_password_hash)


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_invite(user_id):
    """Issues a fresh token (invalidating any older one) and returns it."""
    token = secrets.token_urlsafe(32)
    expires = (timeutil.now_utc() + timedelta(hours=INVITE_HOURS)).strftime("%Y-%m-%d %H:%M:%S")
    db.execute("UPDATE users SET invite_token_hash=?, invite_expires_at=? WHERE id=?", (_hash(token), expires, user_id))
    return token


def find_pending_user(token):
    """The pending user this token belongs to, or None if unknown/used/expired."""
    user = db.query("SELECT * FROM users WHERE invite_token_hash=? AND status='pending'", (_hash(token),), one=True)
    if user is None or not user["invite_expires_at"]:
        return None
    if timeutil.parse_db_utc(user["invite_expires_at"]) < timeutil.now_utc():
        return None
    return user


def activate(user_id, password_hash):
    db.execute(
        "UPDATE users SET password_hash=?, status='active', invite_token_hash=NULL, invite_expires_at=NULL WHERE id=?",
        (password_hash, user_id),
    )
