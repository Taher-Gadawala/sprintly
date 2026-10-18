"""
Shared test fixtures. Every test gets its OWN throw-away SQLite file, so
tests never touch instance/scrumboard.db and never affect each other.

Typical test:

    def test_something(world, login, make_task, make_sprint):
        sprint = make_sprint(status="active")
        task = make_task("Write docs", assignee=world["m1"], sprint_id=sprint)
        client = login("member1@demo.com")
        assert client.post(f"/tasks/{task}/move").status_code == 302

All demo users use the password in PASSWORD.
"""
import os
import sys
from datetime import timedelta

import pytest
from werkzeug.security import generate_password_hash

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import database as db          # noqa: E402
import timeutil                # noqa: E402

PASSWORD = "password123"
_HASH = generate_password_hash(PASSWORD)     # hash ONCE: scrypt is slow and every test creates 6 users


SMTP_SETTINGS = ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "MAIL_FROM")


class _NoRealEmail:
    """Stands in for smtplib.SMTP during tests, so no test can ever reach a real mail server."""
    def __init__(self, *args, **kwargs):
        raise RuntimeError("A test tried to send a real email. Mock smtplib.SMTP in that test instead.")


@pytest.fixture(autouse=True)
def no_real_email(monkeypatch):
    """Tests must never send real email.

    app.py loads the developer's .env, which may hold real Gmail settings. Without this, every
    invite, reset and notification made by the tests was really sent, and mail to the made-up
    test addresses bounced back to the team inbox. Tests that check sending set their own
    SMTP_HOST and mock smtplib.SMTP themselves, which overrides this.
    """
    for name in SMTP_SETTINGS:
        monkeypatch.delenv(name, raising=False)
    import smtplib
    monkeypatch.setattr(smtplib, "SMTP", _NoRealEmail)


def future(days=7):
    """An ISO date `days` from today (Kuala Lumpur)."""
    return (timeutil.today_kl() + timedelta(days=days)).isoformat()


def _columns(table):
    return {r["name"] for r in db.query(f"PRAGMA table_info({table})")}


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    from app import create_app
    return create_app({"TESTING": True, "CSRF_ENABLED": False})


@pytest.fixture
def csrf_app(tmp_path, monkeypatch):
    """Same app but with CSRF checking switched ON."""
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "csrf.db"))
    from app import create_app
    return create_app({"TESTING": True, "CSRF_ENABLED": True})


def _add_user(name, email, role, group_id=None):
    return db.execute(
        "INSERT INTO users (name,email,password_hash,role,group_id) VALUES (?,?,?,?,?)",
        (name, email, _HASH, role, group_id),
    )


@pytest.fixture
def world(app):
    """Two groups. Group 1 has a manager, three members and one board."""
    g1 = db.execute("INSERT INTO groups_ (name) VALUES ('Product Team')")
    g2 = db.execute("INSERT INTO groups_ (name) VALUES ('Other Team')")
    admin = _add_user("Ada Admin", "admin@demo.com", "admin")
    manager = _add_user("Mona Manager", "manager@demo.com", "manager")
    other_manager = _add_user("Olu Other", "manager2@demo.com", "manager")
    db.execute("INSERT INTO group_managers (group_id,user_id) VALUES (?,?)", (g1, manager))
    db.execute("INSERT INTO group_managers (group_id,user_id) VALUES (?,?)", (g2, other_manager))
    m1 = _add_user("Sam Developer", "member1@demo.com", "member", g1)
    m2 = _add_user("Priya Designer", "member2@demo.com", "member", g1)
    m3 = _add_user("Leo Engineer", "member3@demo.com", "member", g1)
    board = db.execute(
        "INSERT INTO boards (group_id,name,tag,created_by) VALUES (?,?,?,?)", (g1, "Website", "WEB-104", manager)
    )
    return dict(g1=g1, g2=g2, admin=admin, manager=manager, other_manager=other_manager,
                m1=m1, m2=m2, m3=m3, board=board)


@pytest.fixture
def login(app):
    def _login(email):
        client = app.test_client()
        resp = client.post("/login", data={"email": email, "password": PASSWORD})
        assert resp.status_code == 302, f"login failed for {email}"
        return client
    return _login


@pytest.fixture
def make_sprint(world):
    def _make(status="planning", scrum_master=None, end_date=None, name="Sprint 1"):
        cols = _columns("sprints")
        values = dict(board_id=world["board"], name=name, scrum_master_id=scrum_master,
                      status=status, end_date=end_date or future(7))
        if status in ("active", "completed"):
            values["start_date"] = timeutil.today_kl().isoformat()
            if "started_at" in cols:
                values["started_at"] = timeutil.now_utc().strftime("%Y-%m-%d %H:%M:%S")
        sid = db.execute(
            f"INSERT INTO sprints ({','.join(values)}) VALUES ({','.join('?' * len(values))})",
            tuple(values.values()),
        )
        for uid in (world["m1"], world["m2"], world["m3"]):
            db.execute("INSERT OR IGNORE INTO sprint_members (sprint_id,user_id) VALUES (?,?)", (sid, uid))
        return sid
    return _make


@pytest.fixture
def make_task(world):
    def _make(title="Task", assignee=None, sprint_id=None, expected_hours=2, stage=None,
              created_by=None, priority="medium", due=None, description=None, type=None):
        values = dict(board_id=world["board"], sprint_id=sprint_id, title=title, description=description,
                      priority=priority, tag="WEB-104", assignee_id=assignee, expected_hours=expected_hours,
                      expected_delivery_date=due, created_by=created_by or world["manager"])
        if stage:
            values["stage"] = stage
        if type:
            values["type"] = type
        return db.execute(
            f"INSERT INTO tasks ({','.join(values)}) VALUES ({','.join('?' * len(values))})",
            tuple(values.values()),
        )
    return _make


def task_row(task_id):
    return db.query("SELECT * FROM tasks WHERE id=?", (task_id,), one=True)


def sprint_row(sprint_id):
    return db.query("SELECT * FROM sprints WHERE id=?", (sprint_id,), one=True)
