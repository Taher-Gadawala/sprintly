"""FS2101-377: the Type column and its list of values."""
import os
import shutil
import sqlite3

import pytest

import database as db
import task_types


def test_new_databases_have_the_type_column_with_default_task(app, world, make_task):
    tid = make_task("Plain")
    assert db.query("SELECT type FROM tasks WHERE id=?", (tid,), one=True)["type"] == "task"


def test_database_refuses_an_unknown_type(app, world):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO tasks (board_id,title,type) VALUES (?,?,?)", (world["board"], "x", "epic"))


def test_existing_tasks_become_tasks_after_the_upgrade(tmp_path, monkeypatch):
    """Build a database that stops before 0007, add tasks, then run the rest."""
    before = tmp_path / "migrations_before"
    before.mkdir()
    for name in os.listdir(db.MIGRATIONS_DIR):
        if name.endswith(".py") and name < "0007":
            shutil.copy(os.path.join(db.MIGRATIONS_DIR, name), before / name)
    real_dir = db.MIGRATIONS_DIR
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "old.db"))
    monkeypatch.setattr(db, "MIGRATIONS_DIR", str(before))
    db.init_db()
    db.execute("INSERT INTO groups_ (name) VALUES ('G')")
    db.execute("INSERT INTO boards (group_id,name,tag) VALUES (1,'B','B-1')")
    db.execute("INSERT INTO tasks (board_id,title,priority) VALUES (1,'old one','high')")
    db.execute("INSERT INTO tasks (board_id,title,stage) VALUES (1,'old two','todo')")
    monkeypatch.setattr(db, "MIGRATIONS_DIR", real_dir)
    db.init_db()
    rows = db.query("SELECT title, type, priority FROM tasks ORDER BY id")
    assert [(r["title"], r["type"]) for r in rows] == [("old one", "task"), ("old two", "task")]
    assert rows[0]["priority"] == "high"                      # nothing else changed
    db.init_db()                                              # running it again is harmless


def test_type_list_has_the_four_types_in_order_with_help():
    assert task_types.VALUES == ("bug", "task", "feature", "us")
    assert [task_types.LABELS[v] for v in task_types.VALUES] == ["Bug", "Task", "Feature", "Story"]
    assert all(task_types.HELP[v] for v in task_types.VALUES)


def test_parse_accepts_known_values_blank_and_rejects_the_rest():
    assert task_types.parse("BUG") == "bug" and task_types.parse(" us ") == "us"
    assert task_types.parse("") == "task" and task_types.parse(None) == "task"
    with pytest.raises(ValueError):
        task_types.parse("epic")


def test_make_task_fixture_can_set_a_type(world, make_task):
    assert db.query("SELECT type FROM tasks WHERE id=?", (make_task("b", type="bug"),), one=True)["type"] == "bug"
