"""Email notifications (FS2101-50).

Three events send an email:
  * a task is assigned to you by someone else
  * a sprint you are part of starts
  * a sprint ends with unfinished tasks that were yours

Rules that apply to all of them:
  * the person who caused the event is never emailed about it
  * only ACTIVE accounts are emailed, and only if their switch on the Profile page is ON
  * a mail server problem never breaks the page: it is logged and the action still succeeds
  * outside tests, mail is sent in a background thread so a slow mail server cannot slow the page down
"""
import logging
import threading

from flask import current_app

import database as db
import mailer

log = logging.getLogger(__name__)


def wants_email(user):
    """True for an active account that has the switch ON."""
    return bool(user) and user["status"] == "active" and bool(user["email_notifications"])


def set_preference(user_id, on):
    db.execute("UPDATE users SET email_notifications=? WHERE id=?", (1 if on else 0, user_id))


def _deliver(messages):
    for to, subject, body in messages:
        try:
            mailer.send_email(to, subject, body)
        except Exception:                               # never let one bad address stop the rest
            log.exception("Notification to %s failed", to)


def dispatch(messages):
    """messages = [(address, subject, body)]. Sends in the background (inline when testing)."""
    messages = list(messages)
    if not messages:
        return
    if current_app.config.get("TESTING"):
        _deliver(messages)
    else:
        threading.Thread(target=_deliver, args=(messages,), daemon=True).start()


def message_for(user_id, subject, body, skip_user_id=None):
    """[(address, subject, body)] for one person, or [] if they should not get it."""
    if user_id is None or user_id == skip_user_id:
        return []
    user = db.query("SELECT * FROM users WHERE id=?", (user_id,), one=True)
    if not wants_email(user):
        return []
    return [(user["email"], subject, f"Hi {user['name']},\n\n{body}\n\nYou can switch these emails off on your Profile page.\n")]
