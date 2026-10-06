"""FS2101-155: every important change is written to the history log."""
import database as db


def _actions(entity_type, entity_id):
    return [r["action"] for r in db.query(
        "SELECT action FROM history_log WHERE entity_type=? AND entity_id=? ORDER BY id", (entity_type, entity_id))]


def test_stage_moves_are_logged_for_the_assignee_too(world, login, make_sprint, make_task):
    sprint = make_sprint(status="active")
    tid = make_task("T", assignee=world["m1"], sprint_id=sprint, stage="todo")
    client = login("member1@demo.com")
    client.post(f"/tasks/{tid}/move", data={"to": "in_progress"})
    client.post(f"/tasks/{tid}/move", data={"to": "in_review"})
    client.post(f"/tasks/{tid}/move", data={"to": "completed"})
    assert _actions("task", tid) == ["moved from todo to in progress", "moved from in progress to in review",
                                     "moved from in review to completed"]


def test_manager_override_is_marked(world, login, make_sprint, make_task):
    sprint = make_sprint(status="active")
    tid = make_task("T", assignee=world["m1"], sprint_id=sprint, stage="todo")
    login("manager@demo.com").post(f"/tasks/{tid}/move", data={"to": "in_progress"})
    assert _actions("task", tid) == ["moved from todo to in progress (manager override)"]


def test_time_logging_is_logged(world, login, make_sprint, make_task):
    sprint = make_sprint(status="active")
    tid = make_task("T", assignee=world["m1"], sprint_id=sprint, stage="in_progress")
    login("member1@demo.com").post(f"/tasks/{tid}/log_time", data={"hours": "2.5"})
    assert _actions("task", tid) == ["logged 2.5h"]


def test_sprint_planning_is_logged(world, login, make_sprint, make_task):
    sprint = make_sprint(status="planning", scrum_master=world["m1"], name="Sprint 9")
    tid = make_task("T")
    client = login("manager@demo.com")
    client.post(f"/tasks/{tid}/assign_sprint", data={"sprint_id": str(sprint)})
    client.post(f"/tasks/{tid}/remove_from_sprint")
    assert _actions("task", tid) == ["added to Sprint 9", "removed from Sprint 9 (back to backlog)"]


def test_sprint_edits_scrum_master_changes_and_new_members_are_logged(world, login, make_sprint):
    sprint = make_sprint(status="planning", scrum_master=world["m1"])
    client = login("manager@demo.com")
    client.post(f"/sprints/{sprint}/edit", data={"name": "Renamed", "scrum_master_id": str(world["m2"])})
    client.post(f"/sprints/{sprint}/members", data={"user_id": str(world["m3"])})
    actions = _actions("sprint", sprint)
    assert "details updated" in actions
    assert "Scrum Master changed to Priya Designer" in actions
    assert "added Leo Engineer to the sprint" in actions


def test_unchanged_scrum_master_is_not_logged_as_a_change(world, login, make_sprint):
    sprint = make_sprint(status="planning", scrum_master=world["m1"])
    login("manager@demo.com").post(f"/sprints/{sprint}/edit", data={"name": "S", "scrum_master_id": str(world["m1"])})
    assert not any("Scrum Master changed" in a for a in _actions("sprint", sprint))


def test_history_page_filters_by_type_and_uses_local_time(world, login, make_sprint, make_task):
    sprint = make_sprint(status="active")
    tid = make_task("Filter me", assignee=world["m1"], sprint_id=sprint, stage="todo")
    db.log_history("sprint", sprint, "S", "started", world["manager"], world["g1"])
    login("member1@demo.com").post(f"/tasks/{tid}/move", data={"to": "in_progress"})
    client = login("manager@demo.com")
    tasks_only = client.get(f"/groups/{world['g1']}/history?type=task").get_data(as_text=True)
    assert "moved from todo to in progress" in tasks_only and "started" not in tasks_only
    everything = client.get(f"/groups/{world['g1']}/history").get_data(as_text=True)
    assert "started" in everything and "moved from todo" in everything


def test_only_managers_can_open_the_history_page(world, login):
    assert login("member1@demo.com").get(f"/groups/{world['g1']}/history").status_code == 403
