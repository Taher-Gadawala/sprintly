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
import errors
import task_types
import timeutil
from auth import can_create_task, can_edit_task, current_user, sidebar_nav
import reports
from blueprints import auth_routes, dashboard, groups, boards, tasks, sprints, team, task_views


def is_production():
    """True when SPRINTLY_ENV=production (set on the live server, never on a laptop)."""
    return os.environ.get("SPRINTLY_ENV", "").strip().lower() == "production"


def create_app(config=None):
    app = Flask(__name__)
    production = is_production()

    secret = os.environ.get("SECRET_KEY")
    if production:
        # The live site must never run on a guessable or temporary key, or with the debugger on.
        if not secret or secret == "change-me" or len(secret) < 32:
            raise RuntimeError("Production needs a real SECRET_KEY of at least 32 characters (see docs/DEPLOYMENT.md).")
        if os.environ.get("FLASK_DEBUG") == "1":
            raise RuntimeError("FLASK_DEBUG must not be 1 in production.")
    elif not secret:
        # No hardcoded fallback in the source any more. A random key works for
        # local dev (you just get logged out when the server restarts).
        secret = secrets.token_hex(32)
        if not (config or {}).get("TESTING"):
            print("WARNING: SECRET_KEY is not set; using a temporary random key. See .env.example.")
    app.config.update(
        SECRET_KEY=secret,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=production,          # cookie only travels over https on the live site
        PREFERRED_URL_SCHEME="https" if production else "http",
        PRODUCTION=production,
        CSRF_ENABLED=True,
    )
    if production:
        # The host puts a proxy in front of the app; trust its X-Forwarded-* headers so
        # invite and reset links are built with the real https address.
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    if config:
        app.config.update(config)

    csrf.init_app(app)
    db.init_db()      # creates missing tables and applies pending migrations

    for module in (auth_routes, dashboard, groups, boards, tasks, sprints, team, task_views, reports):
        app.register_blueprint(module.bp)

    app.jinja_env.globals["can_edit_task"] = can_edit_task       # templates ask the SAME function as the routes
    app.jinja_env.globals["can_create_task"] = can_create_task
    app.jinja_env.globals["is_overdue"] = timeutil.is_overdue     # {% if is_overdue(task) %}

    app.jinja_env.globals["task_types"] = task_types.TYPES           # (value, label, help) for the Type dropdown
    app.jinja_env.globals["task_type_labels"] = task_types.LABELS
    app.jinja_env.globals["task_type_help"] = task_types.HELP

    app.jinja_env.filters["stage_label"] = reports.stage_label     # {{ 'in_review'|stage_label }} -> In review

    app.jinja_env.filters["kl"] = timeutil.format_kl     # {{ row['created_at']|kl }}

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        if app.config["PRODUCTION"]:
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return resp

    @app.route("/healthz")
    def healthz():
        """Smoke-test address: answers without logging in and shows nothing private."""
        try:
            db.query("SELECT 1")
        except Exception:
            return {"status": "database unavailable"}, 503
        return {"status": "ok"}

    @app.context_processor
    def inject_globals():
        user = current_user()
        return dict(
            current_user=user,
            nav=sidebar_nav(user) if user else [],
            today=timeutil.today_kl().isoformat(),     # used for <input min=...> and overdue checks
        )

    errors.register(app)
    _register_cli(app)
    return app


def _register_cli(app):
    import click
    from werkzeug.security import generate_password_hash
    import mailer
    import passwords

    @app.cli.command("create-admin")
    @click.option("--name", prompt=True)
    @click.option("--email", prompt=True)
    @click.password_option(help="10 to 128 characters with upper and lower case, a number and a special character. Typed here, never stored in a file.")
    def create_admin(name, email, password):
        """Create the first admin account:  flask --app app create-admin"""
        email = email.strip().lower()
        if not mailer.is_valid_email(email):
            raise click.ClickException("That is not a valid email address.")
        problem = passwords.error_message(password, email, name)
        if problem:
            raise click.ClickException(problem)
        if db.query("SELECT id FROM users WHERE lower(email)=?", (email,), one=True):
            raise click.ClickException("That email is already registered.")
        db.execute(
            "INSERT INTO users (name, email, password_hash, role, status) VALUES (?, ?, ?, 'admin', 'active')",
            (name.strip(), email, generate_password_hash(password)),
        )
        click.echo(f"Admin {email} created.")

    @app.cli.command("prediction-report")
    def prediction_report():
        """How accurate is the sprint forecast? Replays every started sprint:  flask --app app prediction-report"""
        import prediction
        import stats
        sprints = db.query("SELECT * FROM sprints WHERE status IN ('completed', 'active') AND start_date IS NOT NULL ORDER BY id")
        click.echo(f"{'Sprint':<24}{'Days':>5}{'Predictions':>13}{'Model error (h)':>17}{'Naive error (h)':>17}")
        for sprint in sprints:
            values = [v for _, v in stats.daily_remaining_for(sprint)]
            result = prediction.backtest(values)
            fmt = lambda x: "-" if x is None else f"{x:.2f}"
            click.echo(f"{sprint['name'][:23]:<24}{len(values):>5}{result['samples']:>13}{fmt(result['model_mae']):>17}{fmt(result['naive_mae']):>17}")
        click.echo("Model error = average gap between the predicted and real remaining hours for the NEXT day. "
                   "Naive = guessing tomorrow equals today. Lower is better; '-' means fewer than 4 days of data.")


if __name__ == "__main__":
    # Debug mode exposes an interactive console to anyone who can reach the
    # server, so it is OFF unless you opt in with FLASK_DEBUG=1 in your .env.
    create_app().run(debug=os.environ.get("FLASK_DEBUG") == "1")
