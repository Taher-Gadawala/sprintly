"""FS2101-347: the sprint report groups tasks by stage and remembers each unfinished task's stage."""
import database as db
import reports
from tests.conftest import sprint_row


def _report(sprint):
    return reports.sprint_report(sprint_row(sprint))


def _group(report, stage):
    return next(g for g in report["by_stage"] if g["stage"] == stage)


def _sprint(world, make_sprint, make_task):
    sid = make_sprint(status="active", scrum_master=world["m1"])
    make_task("Done", sprint_id=sid, stage="completed", expected_hours=4)
    make_task("Reviewing", sprint_id=sid, stage="in_review", expected_hours=3)
    make_task("Coding", sprint_id=sid, stage="in_progress", expected_hours=2)
    make_task("Coding too", sprint_id=sid, stage="in_progress", expected_hours=1)
    make_task("Waiting", sprint_id=sid, stage="todo", expected_hours=10)
    return sid


# ---- active sprint ----

def test_active_sprint_groups_every_task_by_its_current_stage(world, make_sprint, make_task):
    r = _report(_sprint(world, make_sprint, make_task))
    assert [g["stage"] for g in r["by_stage"]] == ["todo", "in_progress", "in_review", "completed"]
    assert [(g["count"], g["hours"], g["percent"]) for g in r["by_stage"]] == [(1, 10, 20), (2, 3, 40), (1, 3, 20), (1, 4, 20)]
    assert sum(g["count"] for g in r["by_stage"]) == r["total_tasks"] == 5


def test_stage_with_no_tasks_still_has_a_row(world, make_sprint, make_task):
    sid = make_sprint(status="active")
    make_task("Only one", sprint_id=sid, stage="todo")
    r = _report(sid)
    assert _group(r, "completed")["count"] == 0 and _group(r, "completed")["percent"] == 0
    assert _group(r, "todo")["percent"] == 100


def test_empty_sprint_has_zero_percentages_and_no_crash(world, make_sprint):
    r = _report(make_sprint(status="active"))
    assert [g["percent"] for g in r["by_stage"]] == [0, 0, 0, 0]


def test_active_report_lists_the_stage_next_to_each_open_task(world, login, make_sprint, make_task):
    sid = _sprint(world, make_sprint, make_task)
    page = login("manager@demo.com").get(f"/sprints/{sid}/report").get_data(as_text=True)
    assert "Tasks by stage" in page and "<th>Stage</th>" in page
    assert "In review" in page and "In progress" in page and "To Do" in page


# ---- completing a sprint saves the stage ----

def test_completing_saves_each_unfinished_tasks_stage(world, login, make_sprint, make_task):
    sid = _sprint(world, make_sprint, make_task)
    login("manager@demo.com").post(f"/sprints/{sid}/complete")
    saved = {r["title"]: r["stage_at_completion"] for r in db.query(
        "SELECT t.title, c.stage_at_completion FROM sprint_carryover c JOIN tasks t ON t.id=c.task_id WHERE c.from_sprint_id=?", (sid,))}
    assert saved == {"Reviewing": "in_review", "Coding": "in_progress", "Coding too": "in_progress", "Waiting": "todo"}


def test_task_itself_is_still_reset_to_todo_after_carry_over(world, login, make_sprint, make_task):
    sid = _sprint(world, make_sprint, make_task)
    login("manager@demo.com").post(f"/sprints/{sid}/complete")
    assert {r["stage"] for r in db.query("SELECT stage FROM tasks WHERE title IN ('Reviewing','Coding','Waiting')")} == {"todo"}


def test_completed_sprint_report_still_groups_by_the_saved_stage(world, login, make_sprint, make_task):
    sid = _sprint(world, make_sprint, make_task)
    login("manager@demo.com").post(f"/sprints/{sid}/complete")
    r = _report(sid)
    assert [(g["stage"], g["count"]) for g in r["by_stage"]] == [("todo", 1), ("in_progress", 2), ("in_review", 1), ("completed", 1)]
    page = login("manager@demo.com").get(f"/sprints/{sid}/report").get_data(as_text=True)
    assert "Not recorded" not in page.split("Tasks by type")[0]            # new data: nothing is missing


def test_carrying_to_the_next_sprint_saves_the_stage_too(world, login, make_sprint, make_task):
    sid = _sprint(world, make_sprint, make_task)
    make_sprint(status="planning", name="Next")
    login("manager@demo.com").post(f"/sprints/{sid}/complete", data={"carry": "next"})
    assert _group(_report(sid), "in_review")["count"] == 1


# ---- sprints completed before this change ----

def test_old_carry_over_rows_show_as_not_recorded(world, login, make_sprint, make_task):
    sid = make_sprint(status="completed")
    make_task("Finished", sprint_id=sid, stage="completed", expected_hours=2)
    old = make_task("Left behind", stage="todo", expected_hours=5)
    db.execute("INSERT INTO sprint_carryover (task_id, from_sprint_id) VALUES (?, ?)", (old, sid))      # stage column NULL
    r = _report(sid)
    assert [(g["label"], g["count"], g["hours"]) for g in r["by_stage"]][-1] == ("Not recorded", 1, 5)
    assert _group(r, "completed")["count"] == 1 and _group(r, "completed")["percent"] == 50
    page = login("manager@demo.com").get(f"/sprints/{sid}/report").get_data(as_text=True)
    assert "Not recorded" in page and "finished before Sprintly saved the stage" in page


def test_not_recorded_row_is_hidden_when_nothing_is_missing(world, make_sprint, make_task):
    sid = make_sprint(status="active")
    make_task("A", sprint_id=sid, stage="todo")
    assert all(g["stage"] is not None for g in _report(sid)["by_stage"])


def test_unknown_saved_stage_falls_into_not_recorded(world, make_sprint, make_task):
    sid = make_sprint(status="completed")
    t = make_task("Odd", stage="todo")
    db.execute("INSERT INTO sprint_carryover (task_id, from_sprint_id, stage_at_completion) VALUES (?,?,?)", (t, sid, "banana"))
    assert _report(sid)["by_stage"][-1]["label"] == "Not recorded"


def test_stage_label_helper():
    assert reports.stage_label("in_review") == "In review" and reports.stage_label("todo") == "To Do"
    assert reports.stage_label(None) == "Not recorded" and reports.stage_label("nonsense") == "Not recorded"


def test_percentages_are_shares_of_all_tasks_including_carried_ones(world, login, make_sprint, make_task):
    sid = make_sprint(status="active", scrum_master=world["m1"])
    for i in range(3):
        make_task(f"done{i}", sprint_id=sid, stage="completed")
    make_task("left", sprint_id=sid, stage="in_progress")
    login("manager@demo.com").post(f"/sprints/{sid}/complete")
    r = _report(sid)
    assert _group(r, "completed")["percent"] == 75 and _group(r, "in_progress")["percent"] == 25


def test_migration_adds_the_column_once(app):
    cols = [r["name"] for r in db.query("PRAGMA table_info(sprint_carryover)")]
    assert cols.count("stage_at_completion") == 1
    db.init_db()                                                    # upgrading again changes nothing
    assert [r["name"] for r in db.query("PRAGMA table_info(sprint_carryover)")].count("stage_at_completion") == 1
