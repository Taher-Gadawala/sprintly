"""FS2101-175: time logging is validated and limited to the assignee."""
import pytest

import database as db
import validators


def _logs():
    return db.query("SELECT * FROM time_logs")


@pytest.fixture
def setup(world, make_sprint, make_task):
    sprint = make_sprint(status="active")
    task = make_task("Mine", assignee=world["m1"], sprint_id=sprint, stage="in_progress")
    return sprint, task


def test_assignee_can_log_valid_hours_and_sprint_is_recorded(world, login, setup):
    sprint, task = setup
    assert login("member1@demo.com").post(f"/tasks/{task}/log_time", data={"hours": "1.5", "note": "wrote tests"}).status_code == 302
    row = _logs()[0]
    assert (row["hours"], row["user_id"], row["sprint_id"]) == (1.5, world["m1"], sprint)


@pytest.mark.parametrize("bad", ["-5", "0", "nan", "inf", "25", "", "abc"])
def test_invalid_hours_are_rejected(login, setup, bad):
    _, task = setup
    login("member1@demo.com").post(f"/tasks/{task}/log_time", data={"hours": bad})
    assert _logs() == []


def test_other_member_cannot_log_time_on_my_task(login, setup):
    _, task = setup
    assert login("member2@demo.com").post(f"/tasks/{task}/log_time", data={"hours": "2"}).status_code == 403
    assert _logs() == []


def test_manager_cannot_log_time_for_someone_else(login, setup):
    _, task = setup
    assert login("manager@demo.com").post(f"/tasks/{task}/log_time", data={"hours": "2"}).status_code == 403


def test_cannot_log_on_completed_task(login, setup):
    _, task = setup
    db.execute("UPDATE tasks SET stage='completed' WHERE id=?", (task,))
    login("member1@demo.com").post(f"/tasks/{task}/log_time", data={"hours": "2"})
    assert _logs() == []


def test_cannot_log_when_sprint_not_active(world, login, make_sprint, make_task):
    sprint = make_sprint(status="planning")
    task = make_task("Planned", assignee=world["m1"], sprint_id=sprint)
    login("member1@demo.com").post(f"/tasks/{task}/log_time", data={"hours": "2"})
    backlog = make_task("Backlog", assignee=world["m1"])
    login("member1@demo.com").post(f"/tasks/{backlog}/log_time", data={"hours": "2"})
    assert _logs() == []


def test_note_is_truncated(login, setup):
    _, task = setup
    login("member1@demo.com").post(f"/tasks/{task}/log_time", data={"hours": "1", "note": "x" * 900})
    assert len(_logs()[0]["note"]) == 500


def test_parse_hours_rounds_and_accepts_the_boundary():
    assert validators.parse_hours("24") == 24
    assert validators.parse_hours("0.333") == 0.33
