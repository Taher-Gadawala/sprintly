"""FS2101-162: unfinished tasks are carried over when a sprint completes."""
import database as db
from tests.conftest import sprint_row, task_row


def _active_with_tasks(world, make_sprint, make_task):
    sprint = make_sprint(status="active", scrum_master=world["m1"])
    done = make_task("Done", assignee=world["m1"], sprint_id=sprint, stage="completed")
    doing = make_task("Doing", assignee=world["m2"], sprint_id=sprint, stage="in_progress")
    waiting = make_task("Waiting", assignee=world["m3"], sprint_id=sprint, stage="todo")
    db.execute("INSERT INTO time_logs (task_id,user_id,hours,sprint_id) VALUES (?,?,?,?)", (doing, world["m2"], 2, sprint))
    return sprint, done, doing, waiting


def test_default_sends_unfinished_tasks_to_the_backlog(world, login, make_sprint, make_task):
    sprint, done, doing, waiting = _active_with_tasks(world, make_sprint, make_task)
    login("manager@demo.com").post(f"/sprints/{sprint}/complete")
    assert sprint_row(sprint)["status"] == "completed"
    assert task_row(done)["sprint_id"] == sprint and task_row(done)["stage"] == "completed"
    for tid in (doing, waiting):
        row = task_row(tid)
        assert row["sprint_id"] is None and row["stage"] == "todo" and row["completed_at"] is None
    rows = db.query("SELECT * FROM sprint_carryover WHERE from_sprint_id=?", (sprint,))
    assert {r["task_id"] for r in rows} == {doing, waiting}
    assert all(r["to_sprint_id"] is None for r in rows)


def test_scrum_master_can_choose_the_next_sprint(world, login, make_sprint, make_task):
    sprint, done, doing, waiting = _active_with_tasks(world, make_sprint, make_task)
    nxt = make_sprint(status="planning", name="Sprint 2")
    login("member1@demo.com").post(f"/sprints/{sprint}/complete", data={"carry": "next"})
    assert task_row(doing)["sprint_id"] == nxt and task_row(waiting)["sprint_id"] == nxt
    assert {r["to_sprint_id"] for r in db.query("SELECT * FROM sprint_carryover")} == {nxt}


def test_next_without_a_planning_sprint_changes_nothing(world, login, make_sprint, make_task):
    sprint, done, doing, waiting = _active_with_tasks(world, make_sprint, make_task)
    login("manager@demo.com").post(f"/sprints/{sprint}/complete", data={"carry": "next"})
    assert sprint_row(sprint)["status"] == "active"
    assert task_row(doing)["sprint_id"] == sprint
    assert db.query("SELECT * FROM sprint_carryover") == []


def test_garbage_choice_falls_back_to_backlog(world, login, make_sprint, make_task):
    sprint, done, doing, waiting = _active_with_tasks(world, make_sprint, make_task)
    login("manager@demo.com").post(f"/sprints/{sprint}/complete", data={"carry": "delete-everything"})
    assert task_row(doing)["sprint_id"] is None


def test_logged_hours_stay_with_the_sprint_they_were_logged_in(world, login, make_sprint, make_task):
    import stats
    sprint, done, doing, waiting = _active_with_tasks(world, make_sprint, make_task)
    login("manager@demo.com").post(f"/sprints/{sprint}/complete")
    assert stats.sprint_logged_hours(sprint) == 2
    assert stats.sprint_planned_hours(sprint) == 6          # 3 tasks x 2h, carried ones still count


def test_deleted_tasks_are_not_carried(world, login, make_sprint, make_task):
    sprint, done, doing, waiting = _active_with_tasks(world, make_sprint, make_task)
    db.execute("UPDATE tasks SET deleted_at=datetime('now') WHERE id=?", (waiting,))
    login("manager@demo.com").post(f"/sprints/{sprint}/complete")
    assert {r["task_id"] for r in db.query("SELECT * FROM sprint_carryover")} == {doing}


def test_carry_over_is_written_to_the_history_log(world, login, make_sprint, make_task):
    sprint, done, doing, waiting = _active_with_tasks(world, make_sprint, make_task)
    login("manager@demo.com").post(f"/sprints/{sprint}/complete")
    entry = db.query("SELECT action FROM history_log WHERE entity_type='task' AND entity_id=?", (doing,), one=True)
    assert "carried over" in entry["action"]


def test_form_shows_the_unfinished_count_and_options(world, login, make_sprint, make_task):
    sprint, *_ = _active_with_tasks(world, make_sprint, make_task)
    make_sprint(status="planning", name="Sprint 2")
    page = login("manager@demo.com").get(f"/sprints/{sprint}").get_data(as_text=True)
    assert "2 unfinished tasks" in page and "Return to the backlog" in page and "Sprint 2" in page
