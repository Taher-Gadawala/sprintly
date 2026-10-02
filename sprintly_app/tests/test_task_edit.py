"""FS2101-173: editing a task must not erase fields it did not change."""
import database as db
from tests.conftest import task_row


def test_edit_without_description_or_assignee_keeps_them(world, login, make_task):
    tid = make_task("Write docs", assignee=world["m1"], description="Important details")
    client = login("manager@demo.com")
    # the OLD edit form only sent these fields
    resp = client.post(f"/tasks/{tid}/edit", data={"title": "Write docs v2", "priority": "high",
                                                   "expected_hours": "3", "expected_delivery_date": ""})
    assert resp.status_code == 302
    row = task_row(tid)
    assert row["title"] == "Write docs v2"
    assert row["description"] == "Important details"
    assert row["assignee_id"] == world["m1"]


def test_edit_can_change_description_and_assignee(world, login, make_task):
    tid = make_task("Write docs", assignee=world["m1"], description="old")
    login("manager@demo.com").post(f"/tasks/{tid}/edit", data={
        "title": "Write docs", "description": "new text", "assignee_id": str(world["m2"])})
    row = task_row(tid)
    assert row["description"] == "new text"
    assert row["assignee_id"] == world["m2"]


def test_edit_can_unassign(world, login, make_task):
    tid = make_task("Write docs", assignee=world["m1"])
    login("manager@demo.com").post(f"/tasks/{tid}/edit", data={"title": "Write docs", "assignee_id": ""})
    assert task_row(tid)["assignee_id"] is None


def test_cannot_assign_someone_from_another_group(world, login, make_task):
    outsider = db.execute(
        "INSERT INTO users (name,email,password_hash,role,group_id) VALUES ('Out','out@demo.com','x','member',?)",
        (world["g2"],))
    tid = make_task("Write docs", assignee=world["m1"])
    resp = login("manager@demo.com").post(f"/tasks/{tid}/edit", data={"title": "x", "assignee_id": str(outsider)})
    assert resp.status_code == 400
    assert task_row(tid)["assignee_id"] == world["m1"]


def test_bad_priority_and_hours_are_ignored_or_rejected(world, login, make_task):
    tid = make_task("Write docs", priority="low", expected_hours=2)
    client = login("manager@demo.com")
    client.post(f"/tasks/{tid}/edit", data={"title": "Write docs", "priority": "banana"})
    assert task_row(tid)["priority"] == "low"
    client.post(f"/tasks/{tid}/edit", data={"title": "Write docs", "expected_hours": "-4"})
    assert task_row(tid)["expected_hours"] == 2
