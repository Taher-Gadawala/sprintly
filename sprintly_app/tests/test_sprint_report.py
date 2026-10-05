"""FS2101-159: the sprint report."""
import database as db
import reports


def _finished_sprint(world, login, make_sprint, make_task):
    sprint = make_sprint(status="active", scrum_master=world["m1"])
    done = make_task("Done task", assignee=world["m1"], sprint_id=sprint, expected_hours=4, stage="completed")
    open_ = make_task("Unfinished task", assignee=world["m2"], sprint_id=sprint, expected_hours=6, stage="in_progress")
    db.execute("INSERT INTO time_logs (task_id,user_id,hours,sprint_id) VALUES (?,?,?,?)", (done, world["m1"], 5, sprint))
    db.execute("INSERT INTO time_logs (task_id,user_id,hours,sprint_id) VALUES (?,?,?,?)", (open_, world["m2"], 2, sprint))
    login("manager@demo.com").post(f"/sprints/{sprint}/complete")          # carries 'Unfinished task' to the backlog
    return sprint, done, open_


def _report(sprint):
    return reports.sprint_report(db.query("SELECT * FROM sprints WHERE id=?", (sprint,), one=True))


def test_report_numbers(world, login, make_sprint, make_task):
    sprint, done, open_ = _finished_sprint(world, login, make_sprint, make_task)
    r = _report(sprint)
    assert (r["planned_hours"], r["actual_hours"], r["variance_hours"]) == (10, 7, -3)
    assert [t["title"] for t in r["completed"]] == ["Done task"]
    assert [t["title"] for t in r["carried"]] == ["Unfinished task"] and r["carried"][0]["to_sprint_id"] is None
    assert r["total_tasks"] == 2 and r["completion_rate"] == 50
    assert {m["name"]: m["hours"] for m in r["by_member"]}["Sam Developer"] == 5


def test_report_page_renders_for_a_completed_sprint(world, login, make_sprint, make_task):
    sprint, *_ = _finished_sprint(world, login, make_sprint, make_task)
    page = login("member3@demo.com").get(f"/sprints/{sprint}/report").get_data(as_text=True)
    for text in ("Done task", "Unfinished task", "Backlog", "50%", "Hours by team member"):
        assert text in page


def test_link_is_on_the_sprint_page(world, login, make_sprint, make_task):
    sprint, *_ = _finished_sprint(world, login, make_sprint, make_task)
    assert f"/sprints/{sprint}/report" in login("manager@demo.com").get(f"/sprints/{sprint}").get_data(as_text=True)


def test_active_sprint_report_marks_open_tasks(world, login, make_sprint, make_task):
    sprint = make_sprint(status="active")
    make_task("Still going", assignee=world["m1"], sprint_id=sprint, stage="in_progress")
    page = login("manager@demo.com").get(f"/sprints/{sprint}/report").get_data(as_text=True)
    assert "Still open" in page and "Sprint still in progress" in page


def test_planning_sprint_has_no_report(world, login, make_sprint):
    sprint = make_sprint(status="planning")
    assert login("manager@demo.com").get(f"/sprints/{sprint}/report").status_code == 302


def test_other_groups_cannot_see_the_report(world, login, make_sprint, make_task):
    sprint, *_ = _finished_sprint(world, login, make_sprint, make_task)
    assert login("manager2@demo.com").get(f"/sprints/{sprint}/report").status_code == 403
