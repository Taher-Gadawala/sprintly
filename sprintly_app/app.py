import os
import secrets

try:                                  # optional: load a local .env file if python-dotenv is installed
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from flask import Flask

import csrf
import database as db
import timeutil
from auth import can_create_task, can_edit_task, current_user, sidebar_nav
import reports
from blueprints import auth_routes, dashboard, groups, boards, tasks, sprints, team, task_views


def create_app(config=None):
    app = Flask(__name__)

    secret = os.environ.get("SECRET_KEY")
    if not secret:
        # No hardcoded fallback in the source any more. A random key works for
        # local dev (you just get logged out when the server restarts).
        secret = secrets.token_hex(32)
        if not (config or {}).get("TESTING"):
            print("WARNING: SECRET_KEY is not set; using a temporary random key. See .env.example.")
    app.config.update(
        SECRET_KEY=secret,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        CSRF_ENABLED=True,
    )
    if config:
        app.config.update(config)

    csrf.init_app(app)
    db.init_db()      # creates missing tables and applies pending migrations

    for module in (auth_routes, dashboard, groups, boards, tasks, sprints, team, task_views, reports):
        app.register_blueprint(module.bp)

    app.jinja_env.globals["can_edit_task"] = can_edit_task       # templates ask the SAME function as the routes
    app.jinja_env.globals["can_create_task"] = can_create_task
    app.jinja_env.globals["is_overdue"] = timeutil.is_overdue     # {% if is_overdue(task) %}

    app.jinja_env.filters["kl"] = timeutil.format_kl     # {{ row['created_at']|kl }}

    @app.context_processor
    def inject_globals():
        user = current_user()
        return dict(
            current_user=user,
            nav=sidebar_nav(user) if user else [],
            today=timeutil.today_kl().isoformat(),     # used for <input min=...> and overdue checks
        )

    _register_cli(app)
    return app


def _register_cli(app):
    import click
    from werkzeug.security import generate_password_hash
    import mailer

    @app.cli.command("create-admin")
    @click.option("--name", prompt=True)
    @click.option("--email", prompt=True)
    @click.password_option(help="At least 8 characters. Typed here, never stored in a file.")
    def create_admin(name, email, password):
        """Create the first admin account:  flask --app app create-admin"""
        email = email.strip().lower()
        if not mailer.is_valid_email(email):
            raise click.ClickException("That is not a valid email address.")
        if len(password) < 8:
            raise click.ClickException("Password must be at least 8 characters.")
        if db.query("SELECT id FROM users WHERE lower(email)=?", (email,), one=True):
            raise click.ClickException("That email is already registered.")
        db.execute(
            "INSERT INTO users (name, email, password_hash, role, status) VALUES (?, ?, ?, 'admin', 'active')",
            (name.strip(), email, generate_password_hash(password)),
        )
        click.echo(f"Admin {email} created.")


if __name__ == "__main__":
    # Debug mode exposes an interactive console to anyone who can reach the
    # server, so it is OFF unless you opt in with FLASK_DEBUG=1 in your .env.
    create_app().run(debug=os.environ.get("FLASK_DEBUG") == "1")
