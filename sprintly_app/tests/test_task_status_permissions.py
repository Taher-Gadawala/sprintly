"""FS2101-174: only the assignee (or a manager/admin) may change a task's status."""
import database as db
from tests.conftest import future, task_row


def _setup(world, make_sprint, make_task, assignee="m2"):
    sprint = make_sprint(status="active")
    return make_task("Theirs", assignee=world[assignee] if assignee else None, sprint_id=sprint, stage="in_review")       # Completed is only reachable from In review


def test_other_member_cannot_complete_someone_elses_task(world, login, make_sprint, make_task):
    tid = _setup(world, make_sprint, make_task)             # assigned to member 2
    resp = login("member1@demo.com").post(f"/tasks/{tid}/move", data={"to": "completed"})
    assert resp.status_code == 403
    assert task_row(tid)["stage"] == "in_review"


def test_assignee_can_complete_their_own_task(world, login, make_sprint, make_task):
    tid = _setup(world, make_sprint, make_task)
    resp = login("member2@demo.com").post(f"/tasks/{tid}/move", data={"to": "completed"})
    assert resp.status_code == 302
    assert task_row(tid)["stage"] == "completed"


def test_member_cannot_complete_an_unassigned_task(world, login, make_sprint, make_task):
    tid = _setup(world, make_sprint, make_task, assignee=None)
    assert login("member1@demo.com").post(f"/tasks/{tid}/move", data={"to": "completed"}).status_code == 403


def test_manager_can_override_and_it_is_logged(world, login, make_sprint, make_task):
    tid = _setup(world, make_sprint, make_task)
    assert login("manager@demo.com").post(f"/tasks/{tid}/move", data={"to": "completed"}).status_code == 302
    assert task_row(tid)["stage"] == "completed"
    entry = db.query("SELECT action FROM history_log WHERE entity_id=? AND entity_type='task'", (tid,), one=True)
    assert "override" in entry["action"]


def test_manager_of_another_group_cannot_override(world, login, make_sprint, make_task):
    tid = _setup(world, make_sprint, make_task)
    assert login("manager2@demo.com").post(f"/tasks/{tid}/move", data={"to": "completed"}).status_code == 403


def test_button_hidden_for_non_assignee(world, login, make_sprint, make_task):
    tid = _setup(world, make_sprint, make_task)
    page = login("member1@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert "Assignee only" in page and "Mark completed" not in page


def test_starting_sprint_warns_about_unassigned_tasks(world, login, make_sprint, make_task):
    sprint = make_sprint(status="planning", end_date=future(7), scrum_master=world["m1"])
    make_task("Has owner", assignee=world["m1"], sprint_id=sprint)
    make_task("Orphan task", assignee=None, sprint_id=sprint)
    page = login("manager@demo.com").post(f"/sprints/{sprint}/start", follow_redirects=True).get_data(as_text=True)
    assert "Orphan task" in page and "no assignee" in page
