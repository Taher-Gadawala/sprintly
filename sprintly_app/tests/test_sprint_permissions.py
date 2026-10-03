"""FS2101-176: who may create, edit, start and complete a sprint."""
import database as db
from tests.conftest import future, sprint_row, task_row


def _planning(world, make_sprint, make_task, sm="m1"):
    sprint = make_sprint(status="planning", scrum_master=world[sm] if sm else None)
    make_task("Work", assignee=world["m2"], sprint_id=sprint)
    return sprint


def test_plain_member_cannot_start_a_sprint(world, login, make_sprint, make_task):
    sprint = _planning(world, make_sprint, make_task)              # Scrum Master is member 1
    assert login("member2@demo.com").post(f"/sprints/{sprint}/start").status_code == 403
    assert sprint_row(sprint)["status"] == "planning"


def test_scrum_master_can_start_and_complete(world, login, make_sprint, make_task):
    sprint = _planning(world, make_sprint, make_task)
    client = login("member1@demo.com")
    assert client.post(f"/sprints/{sprint}/start").status_code == 302
    row = sprint_row(sprint)
    assert row["status"] == "active" and row["started_at"]
    assert client.post(f"/sprints/{sprint}/complete").status_code == 302
    assert sprint_row(sprint)["status"] == "completed"


def test_manager_can_start_any_sprint_in_their_group(world, login, make_sprint, make_task):
    sprint = _planning(world, make_sprint, make_task)
    assert login("manager@demo.com").post(f"/sprints/{sprint}/start").status_code == 302


def test_manager_of_another_group_is_blocked(world, login, make_sprint, make_task):
    sprint = _planning(world, make_sprint, make_task)
    assert login("manager2@demo.com").post(f"/sprints/{sprint}/start").status_code == 403


def test_members_cannot_create_edit_or_add_members(world, login, make_sprint):
    sprint = make_sprint(status="planning", scrum_master=world["m1"])
    client = login("member1@demo.com")             # even the Scrum Master cannot edit sprint settings
    assert client.post(f"/boards/{world['board']}/sprints", data={"name": "Mine", "scrum_master_id": str(world["m1"])}).status_code == 403
    assert client.post(f"/sprints/{sprint}/edit", data={"name": "Renamed"}).status_code == 403
    assert client.post(f"/sprints/{sprint}/members", data={"user_id": str(world["m3"])}).status_code == 403


def test_manager_can_create_sprint_with_valid_scrum_master(world, login):
    client = login("manager@demo.com")
    resp = client.post(f"/boards/{world['board']}/sprints",
                       data={"name": "Sprint X", "scrum_master_id": str(world["m3"]), "end_date": future(7)})
    assert resp.status_code == 302
    assert db.query("SELECT scrum_master_id FROM sprints WHERE name='Sprint X'", one=True)["scrum_master_id"] == world["m3"]


def test_forged_scrum_master_is_rejected(world, login):
    outsider = db.execute("INSERT INTO users (name,email,password_hash,role,group_id) VALUES ('O','o@x.com','x','member',?)", (world["g2"],))
    resp = login("manager@demo.com").post(f"/boards/{world['board']}/sprints", data={"name": "Bad", "scrum_master_id": str(outsider)})
    assert resp.status_code == 400
    assert db.query("SELECT id FROM sprints WHERE name='Bad'") == []


def test_cannot_start_without_scrum_master(world, login, make_sprint, make_task):
    sprint = _planning(world, make_sprint, make_task, sm=None)
    login("manager@demo.com").post(f"/sprints/{sprint}/start")
    assert sprint_row(sprint)["status"] == "planning"


def test_sprint_cannot_be_started_twice_and_start_is_not_reset(world, login, make_sprint, make_task):
    sprint = _planning(world, make_sprint, make_task)
    client = login("manager@demo.com")
    client.post(f"/sprints/{sprint}/start")
    first = sprint_row(sprint)
    db.execute("UPDATE sprints SET started_at='2026-01-01 00:00:00', planned_hours=99 WHERE id=?", (sprint,))
    client.post(f"/sprints/{sprint}/start")
    again = sprint_row(sprint)
    assert (again["started_at"], again["planned_hours"]) == ("2026-01-01 00:00:00", 99)


def test_cannot_complete_a_planning_or_completed_sprint(world, login, make_sprint, make_task):
    sprint = _planning(world, make_sprint, make_task)
    client = login("manager@demo.com")
    client.post(f"/sprints/{sprint}/complete")
    assert sprint_row(sprint)["status"] == "planning"
    client.post(f"/sprints/{sprint}/start")
    client.post(f"/sprints/{sprint}/complete")
    stamp = sprint_row(sprint)["completed_at"]
    db.execute("UPDATE sprints SET completed_at='2026-01-01 00:00:00' WHERE id=?", (sprint,))
    client.post(f"/sprints/{sprint}/complete")
    assert sprint_row(sprint)["completed_at"] == "2026-01-01 00:00:00"


def test_completing_keeps_the_original_target_end_date(world, login, make_sprint, make_task):
    sprint = make_sprint(status="planning", scrum_master=world["m1"], end_date=future(9))
    make_task("Work", assignee=world["m2"], sprint_id=sprint)
    client = login("manager@demo.com")
    client.post(f"/sprints/{sprint}/start")
    client.post(f"/sprints/{sprint}/complete")
    assert sprint_row(sprint)["end_date"] == future(9)


def test_only_scrum_master_or_manager_can_plan_tasks_into_a_sprint(world, login, make_sprint, make_task):
    sprint = make_sprint(status="planning", scrum_master=world["m1"])
    tid = make_task("Backlog item", assignee=world["m2"])
    assert login("member2@demo.com").post(f"/tasks/{tid}/assign_sprint", data={"sprint_id": str(sprint)}).status_code == 403
    assert task_row(tid)["sprint_id"] is None
    assert login("member1@demo.com").post(f"/tasks/{tid}/assign_sprint", data={"sprint_id": str(sprint)}).status_code == 302
    assert task_row(tid)["sprint_id"] == sprint


def test_members_cannot_rename_the_board(world, login):
    assert login("member1@demo.com").post(f"/boards/{world['board']}/edit", data={"name": "Hacked"}).status_code == 403
    assert login("member1@demo.com").post(f"/boards/{world['board']}/regenerate_tag").status_code == 403


def test_member_does_not_see_start_button(world, login, make_sprint, make_task):
    _planning(world, make_sprint, make_task)
    page = login("member2@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert "Start sprint" not in page
    page = login("member1@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert "Start sprint" in page
