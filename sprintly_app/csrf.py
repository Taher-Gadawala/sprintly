"""
CSRF protection without extra dependencies.

How it works: each session gets a random token. Every POST must send it back
(hidden input named csrf_token, or an X-CSRF-Token header). static/js/csrf.js
adds the hidden input to every form automatically, so no template needs to
be edited when somebody adds a new form.
"""
import hmac
import secrets

from flask import abort, request, session

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def init_app(app):
    app.jinja_env.globals["csrf_token"] = token

    @app.before_request
    def check_csrf():
        if not app.config.get("CSRF_ENABLED", True) or request.method in SAFE_METHODS:
            return
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
        expected = session.get("_csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400, description="Your session expired or the form was invalid. Go back, refresh the page and try again.")
