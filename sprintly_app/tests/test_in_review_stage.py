"""FS2101-270: the In review stage (To Do -> In progress -> In review -> Completed)."""
import os
import shutil
import sqlite3

import pytest

import database as db
import reports
import stats
from tests.conftest import sprint_row, task_row


def _task(world, make_sprint, make_task, stage, assignee="m1", hours=4):
    sprint = make_sprint(status="active", scrum_master=world["m1"])
    return sprint, make_task("T", assignee=world[assignee], sprint_id=sprint, stage=stage, expected_hours=hours)


def _move(client, tid, to):
    return client.post(f"/tasks/{tid}/move", data={"to": to})


# ---------------- moves ----------------
def test_one_step_at_a_time_in_both_directions(world, login, make_sprint, make_task):
    sprint, tid = _task(world, make_sprint, make_task, "todo")
    client = login("member1@demo.com")
    for target in ("in_progress", "in_review", "completed"):
        _move(client, tid, target)
        assert task_row(tid)["stage"] == target
    for target in ("in_review", "in_progress", "todo"):          # back, one step each time
        _move(client, tid, target)
        assert task_row(tid)["stage"] == target


@pytest.mark.parametrize("start,bad_target", [
    ("todo", "in_review"), ("todo", "completed"), ("in_progress", "completed"),
    ("in_review", "todo"), ("completed", "in_progress"), ("completed", "todo"),
])
def test_skipping_a_step_is_refused(world, login, make_sprint, make_task, start, bad_target):
    sprint, tid = _task(world, make_sprint, make_task, start)
    _move(login("member1@demo.com"), tid, bad_target)
    assert task_row(tid)["stage"] == start


def test_completed_time_is_set_on_completion_and_cleared_when_it_goes_back(world, login, make_sprint, make_task):
    sprint, tid = _task(world, make_sprint, make_task, "in_review")
    client = login("member1@demo.com")
    _move(client, tid, "completed")
    assert task_row(tid)["completed_at"]
    _move(client, tid, "in_review")
    assert task_row(tid)["completed_at"] is None


def test_only_the_assignee_or_a_manager_can_move_a_task_to_review(world, login, make_sprint, make_task):
    sprint, tid = _task(world, make_sprint, make_task, "in_progress", assignee="m2")
    assert _move(login("member1@demo.com"), tid, "in_review").status_code == 403
    assert task_row(tid)["stage"] == "in_progress"
    assert _move(login("manager@demo.com"), tid, "in_review").status_code == 302
    assert task_row(tid)["stage"] == "in_review"
    actions = [r["action"] for r in db.query("SELECT action FROM history_log WHERE entity_id=? AND entity_type='task'", (tid,))]
    assert "moved from in progress to in review (manager override)" in actions


# ---------------- In review counts as unfinished ----------------
def test_in_review_work_stays_on_the_burndown(world, make_sprint, make_task):
    sprint = make_sprint(status="active")
    make_task("Done", sprint_id=sprint, expected_hours=4, stage="completed")
    make_task("Checking", sprint_id=sprint, expected_hours=6, stage="in_review")
    db.execute("UPDATE tasks SET completed_at=datetime('now') WHERE stage='completed'")
    series = stats.burndown_series(db.query("SELECT * FROM sprints WHERE id=?", (sprint,), one=True))
    assert series["actual"][-1]["y"] == 6                          # the In review task's 6h are still remaining


def test_report_lists_in_review_tasks_as_not_finished(world, make_sprint, make_task):
    sprint = make_sprint(status="active")
    make_task("Checking", sprint_id=sprint, stage="in_review")
    report = reports.sprint_report(sprint_row(sprint))
    assert [t["title"] for t in report["still_open"]] == ["Checking"] and report["completed"] == []


def test_completing_the_sprint_sends_in_review_tasks_back_to_the_backlog(world, login, make_sprint, make_task):
    sprint, tid = _task(world, make_sprint, make_task, "in_review")
    login("manager@demo.com").post(f"/sprints/{sprint}/complete")
    row = task_row(tid)
    assert row["sprint_id"] is None and row["stage"] == "todo" and row["completed_at"] is None
    assert db.query("SELECT task_id FROM sprint_carryover WHERE from_sprint_id=?", (sprint,))[0]["task_id"] == tid


def test_complete_form_counts_in_review_tasks_as_unfinished(world, login, make_sprint, make_task):
    sprint = make_sprint(status="active", scrum_master=world["m1"])
    make_task("A", sprint_id=sprint, stage="todo")
    make_task("B", sprint_id=sprint, stage="in_review")
    make_task("C", sprint_id=sprint, stage="completed")
    page = login("manager@demo.com").get(f"/sprints/{sprint}").get_data(as_text=True)
    assert "2 unfinished tasks" in page


# ---------------- pages ----------------
def test_board_and_sprint_page_show_the_in_review_column(world, login, make_sprint, make_task):
    sprint = make_sprint(status="active")
    client = login("manager@demo.com")
    for url in (f"/boards/{world['board']}", f"/sprints/{sprint}"):
        page = client.get(url).get_data(as_text=True)
        assert "In review" in page and "Nothing in review" in page
    make_task("Checking", sprint_id=sprint, stage="in_review")
    page = client.get(f"/sprints/{sprint}").get_data(as_text=True)
    assert "1 in review" in page and page.index("In progress") < page.index("In review") < page.index("Completed (")


def test_task_detail_and_my_tasks_show_the_new_stage(world, login, make_sprint, make_task):
    sprint, tid = _task(world, make_sprint, make_task, "in_review")
    client = login("member1@demo.com")
    assert "in review" in client.get(f"/tasks/{tid}").get_data(as_text=True)
    assert "badge-in_review" in client.get("/my-tasks").get_data(as_text=True)


# ---------------- database upgrade ----------------
@pytest.fixture
def db_before_0005(tmp_path, monkeypatch):
    """A database upgraded only as far as the migrations BEFORE this ticket, with real-looking tasks in it."""
    real_dir = db.MIGRATIONS_DIR
    older = tmp_path / "migrations_before"
    older.mkdir()
    for name in os.listdir(real_dir):
        if name.endswith(".py") and not name.startswith("0005"):
            shutil.copy(os.path.join(real_dir, name), older / name)
    path = str(tmp_path / "old.db")
    monkeypatch.setattr(db, "DB_PATH", path)
    monkeypatch.setattr(db, "MIGRATIONS_DIR", str(older))
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    with open(db.SCHEMA_PATH) as handle:
        conn.executescript(handle.read())
    db.run_migrations(conn)
    conn.execute("INSERT INTO groups_ (name) VALUES ('G')")
    conn.execute("INSERT INTO boards (group_id,name,tag) VALUES (1,'B','B-1')")
    conn.execute("INSERT INTO sprints (board_id,name,status) VALUES (1,'S','active')")
    conn.execute("INSERT INTO tasks (board_id,sprint_id,title,stage,expected_hours) VALUES (1,1,'a','todo',2)")
    conn.execute("INSERT INTO tasks (board_id,sprint_id,title,stage,expected_hours) VALUES (1,1,'b','in_progress',3)")
    conn.execute("INSERT INTO tasks (board_id,sprint_id,title,stage,expected_hours,completed_at) VALUES (1,1,'c','completed',5,'2026-10-02 08:00:00')")
    conn.commit()
    monkeypatch.setattr(db, "MIGRATIONS_DIR", real_dir)          # now the NEW migration is visible again
    yield conn
    conn.close()


def test_migration_keeps_every_task_and_allows_the_new_stage(db_before_0005):
    conn = db_before_0005
    with pytest.raises(sqlite3.IntegrityError):                   # not allowed before the upgrade
        conn.execute("INSERT INTO tasks (board_id,title,stage) VALUES (1,'x','in_review')")
    conn.rollback()
    assert db.run_migrations(conn) == ["0005_in_review_stage.py"]
    rows = {r["title"]: r for r in conn.execute("SELECT * FROM tasks")}
    assert {k: v["stage"] for k, v in rows.items()} == {"a": "todo", "b": "in_progress", "c": "completed"}
    assert rows["c"]["completed_at"] == "2026-10-02 08:00:00" and rows["c"]["expected_hours"] == 5
    conn.execute("INSERT INTO tasks (board_id,title,stage) VALUES (1,'new','in_review')")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO tasks (board_id,title,stage) VALUES (1,'bad','banana')")
    assert conn.execute("SELECT id FROM tasks WHERE title='new'").fetchone()["id"] > 3          # ids keep counting up


def test_migration_runs_only_once(db_before_0005):
    assert db.run_migrations(db_before_0005) and db.run_migrations(db_before_0005) == []
