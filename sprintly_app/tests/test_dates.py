"""FS2101-170: past dates are rejected; today comes from Kuala Lumpur time."""
from datetime import date, timedelta

import pytest

import database as db
import timeutil
import validators
from tests.conftest import future, sprint_row, task_row


def _past(days=1):
    return (timeutil.today_kl() - timedelta(days=days)).isoformat()


def test_validators_use_today_as_the_boundary():
    today = date(2026, 10, 1)
    assert validators.check_not_in_past("2026-10-01", today=today) == "2026-10-01"
    with pytest.raises(ValueError):
        validators.check_not_in_past("2026-09-30", today=today)
    with pytest.raises(ValueError):
        validators.check_after_today("2026-10-01", today=today)       # a sprint cannot end today
    assert validators.check_after_today("2026-10-02", today=today) == "2026-10-02"
    with pytest.raises(ValueError):
        validators.parse_date("not-a-date")


def test_create_task_rejects_past_due_date(world, login):
    client = login("manager@demo.com")
    client.post(f"/boards/{world['board']}/tasks", data={"title": "Late", "expected_delivery_date": _past()})
    assert db.query("SELECT id FROM tasks WHERE title='Late'") == []
    client.post(f"/boards/{world['board']}/tasks", data={"title": "On time", "expected_delivery_date": future(3)})
    assert db.query("SELECT id FROM tasks WHERE title='On time'")


def test_due_today_is_allowed(world, login):
    login("manager@demo.com").post(f"/boards/{world['board']}/tasks",
                                   data={"title": "Today", "expected_delivery_date": timeutil.today_kl().isoformat()})
    assert db.query("SELECT id FROM tasks WHERE title='Today'")


def test_edit_rejects_a_new_past_date(world, login, make_task):
    tid = make_task("T", due=future(5))
    login("manager@demo.com").post(f"/tasks/{tid}/edit", data={"title": "T", "expected_delivery_date": _past()})
    assert task_row(tid)["expected_delivery_date"] == future(5)


def test_already_overdue_task_can_still_be_renamed(world, login, make_task):
    tid = make_task("Old name", due=_past(10))
    login("manager@demo.com").post(f"/tasks/{tid}/edit", data={"title": "New name", "expected_delivery_date": _past(10)})
    row = task_row(tid)
    assert row["title"] == "New name" and row["expected_delivery_date"] == _past(10)


def test_sprint_end_date_must_be_after_today(world, login):
    client = login("manager@demo.com")
    for bad in (_past(), timeutil.today_kl().isoformat()):
        client.post(f"/boards/{world['board']}/sprints", data={"name": "Bad", "end_date": bad})
    assert db.query("SELECT id FROM sprints WHERE name='Bad'") == []
    client.post(f"/boards/{world['board']}/sprints", data={"name": "Good", "end_date": future(7)})
    assert db.query("SELECT id FROM sprints WHERE name='Good'")


def test_editing_sprint_to_a_past_end_date_is_rejected(world, login, make_sprint):
    sprint = make_sprint(status="planning", end_date=future(7))
    login("manager@demo.com").post(f"/sprints/{sprint}/edit", data={"name": "S", "end_date": _past()})
    assert sprint_row(sprint)["end_date"] == future(7)


def test_sprint_whose_end_date_passed_cannot_be_started(world, login, make_sprint, make_task):
    sprint = make_sprint(status="planning", scrum_master=world["m1"], end_date=_past(2))
    make_task("Work", assignee=world["m2"], sprint_id=sprint)
    login("manager@demo.com").post(f"/sprints/{sprint}/start")
    assert sprint_row(sprint)["status"] == "planning"


def test_warning_when_task_is_due_after_the_sprint_ends(world, login, make_sprint, make_task):
    sprint = make_sprint(status="planning", scrum_master=world["m1"], end_date=future(5))
    tid = make_task("Due late", due=future(20))
    page = login("manager@demo.com").post(f"/tasks/{tid}/assign_sprint", data={"sprint_id": str(sprint)},
                                          follow_redirects=True).get_data(as_text=True)
    assert task_row(tid)["sprint_id"] == sprint       # warned, not blocked
    assert "Heads up" in page


def test_date_inputs_have_a_min_attribute(world, login):
    page = login("manager@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert f'min="{timeutil.today_kl().isoformat()}"' in page
