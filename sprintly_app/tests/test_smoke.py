"""Does the app start, can people log in, is CSRF enforced?"""
import re

import database as db
from tests.conftest import PASSWORD


def test_app_starts_and_migrations_table_exists(app, world):
    rows = db.query("SELECT name FROM sqlite_master WHERE type='table' AND name='schema_migrations'")
    assert rows


def test_login_page_loads(app):
    assert app.test_client().get("/login").status_code == 200


def test_good_login_redirects_and_bad_login_does_not(app, world):
    client = app.test_client()
    assert client.post("/login", data={"email": "member1@demo.com", "password": "wrong"}).status_code == 200
    assert client.post("/login", data={"email": "member1@demo.com", "password": PASSWORD}).status_code == 302


def test_post_without_csrf_token_is_rejected(csrf_app):
    client = csrf_app.test_client()
    assert client.post("/login", data={"email": "a@b.com", "password": "x"}).status_code == 400


def test_post_with_csrf_token_is_accepted(csrf_app):
    client = csrf_app.test_client()
    page = client.get("/login").get_data(as_text=True)
    token = re.search(r'name="csrf-token" content="(\w+)"', page).group(1)
    resp = client.post("/login", data={"email": "a@b.com", "password": "x", "csrf_token": token})
    assert resp.status_code == 200      # normal "incorrect password" page, not a 400


def test_failed_query_does_not_lock_database(app, world):
    try:
        db.execute("INSERT INTO users (name) VALUES ('missing required columns')")
    except Exception:
        pass
    # would raise "database is locked" if the failed statement leaked its connection
    db.execute("INSERT INTO groups_ (name) VALUES ('Still works')")
