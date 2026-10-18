"""showcase_data.py builds a realistic demo database for the pitch (FS2101-296)."""
import re
import sqlite3

import pytest
from werkzeug.security import check_password_hash

import database as db
import showcase_data
import stats
import timeutil

PASSWORD = "Sprint123!"


@pytest.fixture
def showcase(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", db.DB_PATH)          # put the test database back afterwards
    path = str(tmp_path / "showcase.db")
    showcase_data.build(path, PASSWORD)
    return path


def _rows(path, sql, params=()):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def test_every_account_gets_the_one_password_and_spares_have_notifications_off(showcase):
    users = {r["email"]: r for r in _rows(showcase, "SELECT * FROM users")}
    assert len(users) == len(showcase_data.PEOPLE)
    assert all(check_password_hash(u["password_hash"], PASSWORD) for u in users.values())
    assert users["tgad0002@student.monash.edu"]["role"] == "admin"
    assert users["tgad0002@student.monash.edu"]["email_notifications"] == 1
    assert all(u["email_notifications"] == 0 for e, u in users.items() if e.startswith("sprintly.kodit+"))


def test_boards_get_app_style_tags_and_the_projects_are_not_sprintly(showcase):
    boards = _rows(showcase, "SELECT name, tag FROM boards")
    assert {b["name"] for b in boards} == {"FreshCart Delivery App", "MediBook Clinic Portal"}
    assert all(re.fullmatch(r"[A-Z]{3}-\d{3}", b["tag"]) and b["tag"][:3] == b["name"][:3].upper() for b in boards)


def test_sprints_cover_every_state_and_the_active_sprint_has_a_prediction(showcase, monkeypatch):
    statuses = [r["status"] for r in _rows(showcase, "SELECT status FROM sprints")]
    assert statuses.count("active") == 2 and "planning" in statuses and statuses.count("completed") >= 6
    monkeypatch.setattr(db, "DB_PATH", showcase)
    active = db.query("SELECT * FROM sprints WHERE name LIKE 'Sprint 3%'", one=True)
    result = stats.burndown_series(active)
    assert result["prediction"]["message"].startswith(("On track", "At risk"))
    assert len(result["actual"]) > 10


def test_there_are_overdue_tasks_carry_overs_and_all_four_task_types(showcase, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", showcase)
    tasks = db.query("SELECT * FROM tasks WHERE deleted_at IS NULL")
    assert sum(timeutil.is_overdue(t) for t in tasks) >= 3
    assert {t["type"] for t in tasks} == {"us", "bug", "feature", "task"}
    assert db.query("SELECT COUNT(*) AS n FROM sprint_carryover", one=True)["n"] >= 3
    assert db.query("SELECT COUNT(*) AS n FROM history_log WHERE action='deleted'", one=True)["n"] == 1


def test_nothing_is_dated_in_the_future(showcase):
    now = timeutil.now_utc().strftime("%Y-%m-%d %H:%M:%S")
    for table, col in (("time_logs", "created_at"), ("tasks", "completed_at"), ("history_log", "timestamp")):
        latest = _rows(showcase, f"SELECT MAX({col}) AS m FROM {table}")[0]["m"]
        assert latest <= now


def test_pages_work_with_the_showcase_data(showcase, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", showcase)
    from app import create_app
    client = create_app({"TESTING": True, "CSRF_ENABLED": False}).test_client()
    assert client.post("/login", data={"email": "tgad0002@student.monash.edu", "password": PASSWORD}).status_code == 302
    board = db.query("SELECT id FROM boards WHERE name LIKE 'FreshCart%'", one=True)["id"]
    group = db.query("SELECT id FROM groups_", one=True)["id"]
    for url in ["/", "/my-tasks", "/team", f"/boards/{board}", f"/groups/{group}/history"] + \
               [f"/sprints/{r['id']}" for r in db.query("SELECT id FROM sprints WHERE status != 'planning'")]:
        assert client.get(url).status_code == 200, url


def test_an_existing_database_is_kept_as_a_backup(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", db.DB_PATH)
    path = tmp_path / "scrumboard.db"
    path.write_bytes(b"old data")
    backup = showcase_data.build(str(path), PASSWORD)
    assert backup and open(backup, "rb").read() == b"old data"


def test_a_password_that_breaks_the_rules_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", db.DB_PATH)
    with pytest.raises(SystemExit):
        showcase_data.build(str(tmp_path / "x.db"), "password")
    assert not (tmp_path / "x.db").exists()


def test_main_asks_for_the_password_twice_and_prints_the_accounts(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(db, "DB_PATH", db.DB_PATH)
    answers = iter(["weak", PASSWORD, "different", PASSWORD, PASSWORD])
    monkeypatch.setattr(showcase_data.getpass, "getpass", lambda prompt="": next(answers))
    showcase_data.main(["--db", str(tmp_path / "demo.db")])
    out = capsys.readouterr().out
    assert "Showcase data is ready" in out and "tgad0002@student.monash.edu" in out
    assert "(email notifications off)" in out


def test_the_default_database_is_the_one_the_app_uses(monkeypatch, tmp_path):
    monkeypatch.setenv("SPRINTLY_DB", str(tmp_path / "from_env.db"))
    assert showcase_data.default_db_path() == str(tmp_path / "from_env.db")
