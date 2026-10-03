"""FS2101-161: the Sprint 2 migration upgrades an OLD database without losing data."""
import sqlite3

import pytest

import database as db


@pytest.fixture
def old_db(tmp_path, monkeypatch):
    """A database exactly as Sprint 1 left it (schema.sql only, no migrations)."""
    path = str(tmp_path / "old.db")
    monkeypatch.setattr(db, "DB_PATH", path)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    with open(db.SCHEMA_PATH) as f:
        conn.executescript(f.read())
    conn.execute("INSERT INTO groups_ (name) VALUES ('G')")
    conn.execute("INSERT INTO boards (group_id,name,tag) VALUES (1,'B','B-1')")
    conn.execute("INSERT INTO sprints (board_id,name,status,start_date,end_date) VALUES (1,'S1','active','2026-10-01','2026-10-10')")
    conn.execute("INSERT INTO sprints (board_id,name,status) VALUES (1,'S2','planning')")
    # backlog task, planning task, running task, finished task (all 'in_progress' = old default)
    conn.execute("INSERT INTO tasks (board_id,sprint_id,title,stage) VALUES (1,NULL,'backlog','in_progress')")
    conn.execute("INSERT INTO tasks (board_id,sprint_id,title,stage) VALUES (1,2,'planned','in_progress')")
    conn.execute("INSERT INTO tasks (board_id,sprint_id,title,stage) VALUES (1,1,'running','in_progress')")
    conn.execute("INSERT INTO tasks (board_id,sprint_id,title,stage) VALUES (1,1,'finished','completed')")
    conn.execute("INSERT INTO time_logs (task_id,user_id,hours) VALUES (4,1,2.5)")
    conn.commit()
    yield conn
    conn.close()


def test_migration_converts_existing_data(old_db):
    applied = db.run_migrations(old_db)
    assert "0002_sprint2_schema.py" in applied
    stages = {r["title"]: r["stage"] for r in old_db.execute("SELECT title, stage FROM tasks")}
    assert stages == {"backlog": "todo", "planned": "todo", "running": "in_progress", "finished": "completed"}
    finished = old_db.execute("SELECT completed_at FROM tasks WHERE title='finished'").fetchone()
    assert finished["completed_at"] is not None
    log = old_db.execute("SELECT sprint_id FROM time_logs").fetchone()
    assert log["sprint_id"] == 1
    sprint = old_db.execute("SELECT started_at FROM sprints WHERE id=1").fetchone()
    assert sprint["started_at"].startswith("2026-10-01")


def test_new_tasks_default_to_todo_and_bad_stage_is_rejected(old_db):
    db.run_migrations(old_db)
    old_db.execute("INSERT INTO tasks (board_id,title) VALUES (1,'new')")
    assert old_db.execute("SELECT stage FROM tasks WHERE title='new'").fetchone()["stage"] == "todo"
    with pytest.raises(sqlite3.IntegrityError):
        old_db.execute("INSERT INTO tasks (board_id,title,stage) VALUES (1,'bad','banana')")


def test_migrations_run_only_once(old_db):
    first = db.run_migrations(old_db)
    second = db.run_migrations(old_db)
    assert first and second == []
