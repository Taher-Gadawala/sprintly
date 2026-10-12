"""FS2101-323: production mode is safe by default (secret key, cookies, headers, health check)."""
import importlib

import pytest

import database as db
from app import create_app

GOOD_KEY = "k" * 40


@pytest.fixture
def prod_env(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "prod.db"))
    monkeypatch.setenv("SPRINTLY_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", GOOD_KEY)
    monkeypatch.delenv("FLASK_DEBUG", raising=False)


def test_production_refuses_to_start_without_a_real_secret_key(prod_env, monkeypatch):
    for bad in ("", "change-me", "short"):
        monkeypatch.setenv("SECRET_KEY", bad)
        with pytest.raises(RuntimeError, match="SECRET_KEY"):
            create_app()
    monkeypatch.delenv("SECRET_KEY")
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app()


def test_production_refuses_debug_mode(prod_env, monkeypatch):
    monkeypatch.setenv("FLASK_DEBUG", "1")
    with pytest.raises(RuntimeError, match="FLASK_DEBUG"):
        create_app()


def test_production_session_cookie_is_secure_httponly_and_samesite(prod_env):
    app = create_app({"TESTING": True, "CSRF_ENABLED": False})
    from werkzeug.security import generate_password_hash
    db.execute("INSERT INTO users (name,email,password_hash,role) VALUES (?,?,?,?)",
               ("Ada", "ada@example.com", generate_password_hash("password123"), "admin"))
    client = app.test_client()
    resp = client.post("/login", data={"email": "ada@example.com", "password": "password123"},
                       base_url="https://example.com")
    cookie = resp.headers["Set-Cookie"]
    assert "Secure" in cookie and "HttpOnly" in cookie and "SameSite=Lax" in cookie


def test_development_cookie_is_not_secure_so_http_localhost_still_works(app, world):
    client = app.test_client()
    resp = client.post("/login", data={"email": "admin@demo.com", "password": "password123"})
    assert "Secure" not in resp.headers["Set-Cookie"]
    assert "HttpOnly" in resp.headers["Set-Cookie"]


def test_every_response_has_the_security_headers(app):
    resp = app.test_client().get("/login")
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["Referrer-Policy"] == "same-origin"
    assert "Strict-Transport-Security" not in resp.headers          # only on the https live site


def test_production_adds_hsts(prod_env):
    app = create_app({"TESTING": True})
    resp = app.test_client().get("/login", base_url="https://example.com")
    assert resp.headers["Strict-Transport-Security"].startswith("max-age=")


def test_healthz_needs_no_login_and_shows_nothing_private(app):
    resp = app.test_client().get("/healthz")
    assert resp.status_code == 200 and resp.get_json() == {"status": "ok"}


def test_healthz_reports_503_when_the_database_is_gone(app, monkeypatch):
    def broken(*a, **k):
        raise RuntimeError("db down")
    monkeypatch.setattr(db, "query", broken)
    resp = app.test_client().get("/healthz")
    assert resp.status_code == 503 and "db down" not in resp.get_data(as_text=True)


def test_wsgi_module_exposes_app_and_application(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "wsgi.db"))
    monkeypatch.delenv("SPRINTLY_ENV", raising=False)
    import sys
    sys.modules.pop("wsgi", None)
    wsgi = importlib.import_module("wsgi")
    assert wsgi.app is wsgi.application
    sys.modules.pop("wsgi", None)
