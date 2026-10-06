"""
Sends email through any SMTP server configured in the environment:

    SMTP_HOST, SMTP_PORT (default 587), SMTP_USER, SMTP_PASSWORD, MAIL_FROM

For the demo use a Mailtrap sandbox or a Gmail app password. Never commit
credentials -- they belong in .env, which is git-ignored.

With FLASK_DEBUG=1 (your own laptop only) every email is ALSO printed in the terminal,
so the invite link is always visible as a backup, whether or not SMTP is set up:
  - SMTP set     -> the email is sent AND a copy is printed
  - SMTP not set -> the copy is printed only (nothing is sent)
With FLASK_DEBUG=0 nothing is printed. If SMTP_HOST is not set, sending reports
failure so the UI can tell the admin instead of silently pretending an invite went out.
"""
import logging
import os
import re
import smtplib
from email.message import EmailMessage

log = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def is_valid_email(value):
    return bool(value) and len(value) <= 254 and EMAIL_RE.match(value) is not None


def _print_copy(to, subject, body, reason):
    print(f"\n--- DEV EMAIL ({reason}) ---\nTo: {to}\nSubject: {subject}\n\n{body}\n---------------------------\n", flush=True)


def send_email(to, subject, body):
    """Returns True if the message was handed to a mail server, or (SMTP not set) printed in dev mode."""
    host = os.environ.get("SMTP_HOST")
    debug = os.environ.get("FLASK_DEBUG") == "1"
    if debug:
        # Developer backup: the invite link is always visible in the terminal as well.
        _print_copy(to, subject, body, "also being sent by email" if host else "SMTP not configured")
        if not host:
            return True
    elif not host:
        return False
    msg = EmailMessage()
    msg["From"] = os.environ.get("MAIL_FROM", os.environ.get("SMTP_USER", "no-reply@sprintly.local"))
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", "587")), timeout=15) as smtp:
            smtp.starttls()
            if os.environ.get("SMTP_USER"):
                smtp.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
            smtp.send_message(msg)
        return True
    except Exception:                       # never crash a request because mail is down
        log.exception("Could not send email to %s", to)
        return False
