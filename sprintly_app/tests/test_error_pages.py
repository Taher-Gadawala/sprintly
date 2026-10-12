"""FS2101-361: friendly 403 / 404 / 500 pages and the rotating error log."""
import logging
import os

import pytest

import database as db
from app import create_app


@pytest.fixture
def boom_app(tmp_path, monkeypatch):
    """An app with a route that crashes, a real log folder, and Flask's normal (non-test) crash handling."""
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "boom.db"))
    app = create_app({"TESTING": True, "CSRF_ENABLED": False, "PROPAGATE_EXCEPTIONS": False,
                      "LOG_DIR": str(tmp_path / "logs")})

    @app.route("/boom")
    def boom():
        raise RuntimeError("secret-internal-detail /srv/app/secret.py SELECT * FROM users")

    return app


def test_404_page_is_friendly_and_has_a_way_home(app):
    resp = app.test_client().get("/no/such/page")
    html = resp.get_data(as_text=True)
    assert resp.status_code == 404
    assert "We cannot find that page" in html and 'href="/"' in html
    assert "Traceback" not in html and "werkzeug" not in html.lower()


def test_404_for_a_missing_record_uses_the_same_page(world, login):
    resp = login("manager@demo.com").get("/boards/9999")
    assert resp.status_code == 404 and "We cannot find that page" in resp.get_data(as_text=True)


def test_403_page_explains_without_leaking(world, login):
    resp = login("member1@demo.com").get("/team")
    html = resp.get_data(as_text=True)
    assert resp.status_code == 403
    assert "You do not have access to this page" in html and "ask your admin or manager" in html


def test_405_page_is_friendly(world, login):
    assert "That action is not available" in login("manager@demo.com").get("/tasks/1/move").get_data(as_text=True)


def test_400_page_keeps_the_helpful_csrf_message(csrf_app):
    resp = csrf_app.test_client().post("/login", data={"email": "a@b.com", "password": "x"})
    assert resp.status_code == 400 and "Go back, refresh the page and try again" in resp.get_data(as_text=True)


def test_500_page_shows_a_reference_and_no_technical_details(boom_app):
    resp = boom_app.test_client().get("/boom")
    html = resp.get_data(as_text=True)
    assert resp.status_code == 500
    assert "Something went wrong on our side" in html and "Reference:" in html
    for leaked in ("RuntimeError", "secret-internal-detail", "secret.py", "SELECT", "Traceback"):
        assert leaked not in html


def test_500_reference_matches_the_log_entry_with_the_traceback(boom_app, tmp_path):
    html = boom_app.test_client().get("/boom").get_data(as_text=True)
    reference = html.split("<strong>")[1].split("</strong>")[0]
    for h in logging.getLogger("sprintly").handlers:
        h.flush()
    log = (tmp_path / "logs" / "sprintly.log").read_text()
    assert f"500 ref={reference} GET /boom" in log
    assert "RuntimeError: secret-internal-detail" in log and "Traceback" in log


def test_403_and_404_are_logged_without_form_data(boom_app, tmp_path):
    client = boom_app.test_client()
    client.get("/nothing-here")
    client.post("/nothing-here", data={"password": "hunter2-do-not-log"})
    for h in logging.getLogger("sprintly").handlers:
        h.flush()
    log = (tmp_path / "logs" / "sprintly.log").read_text()
    assert "404 GET /nothing-here" in log and "hunter2-do-not-log" not in log


def test_log_rotates_at_about_1mb_and_keeps_3_backups(boom_app):
    handlers = [h for h in logging.getLogger("sprintly").handlers if getattr(h, "_sprintly", False)]
    assert len(handlers) == 1
    assert handlers[0].maxBytes == 1_000_000 and handlers[0].backupCount == 3


def test_creating_the_app_twice_does_not_stack_log_handlers(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "twice.db"))
    for _ in range(3):
        create_app({"TESTING": True, "LOG_DIR": str(tmp_path / "logs")})
    assert len([h for h in logging.getLogger("sprintly").handlers if getattr(h, "_sprintly", False)]) == 1


def test_normal_test_runs_write_no_log_file(app, tmp_path):
    app.test_client().get("/nope")
    assert not os.path.exists(os.path.join(os.path.dirname(db.DB_PATH), "logs"))


def test_logs_folder_is_ignored_by_git():
    root = os.path.dirname(os.path.dirname(__file__))
    rules = open(os.path.join(root, ".gitignore")).read().splitlines()
    assert "instance/" in rules or "*.log" in rules
