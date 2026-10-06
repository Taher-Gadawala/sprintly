"""FS2101-267: people can see, correct and undo their own time entries from the board card."""
import database as db
from tests.conftest import task_row


def _setup(world, make_sprint, make_task):
    sprint = make_sprint(status="active")
    task = make_task("Mine", assignee=world["m1"], sprint_id=sprint, stage="in_progress", expected_hours=8)
    mine = db.execute("INSERT INTO time_logs (task_id,user_id,hours,note,sprint_id) VALUES (?,?,?,?,?)",
                      (task, world["m1"], 2, "first pass", sprint))
    return sprint, task, mine


def _board(client, world):
    return client.get(f"/boards/{world['board']}").get_data(as_text=True)


def test_popup_lists_my_own_entries_with_edit_and_delete(world, login, make_sprint, make_task):
    _setup(world, make_sprint, make_task)
    page = _board(login("member1@demo.com"), world)
    assert "Your entries on this task" in page and "first pass" in page and "2.00h" in page
    assert "Delete this time entry?" in page
    # the time-entry buttons have their own wording so they are not confused with the task's Edit button
    assert "Edit entry" in page and "Delete entry" in page and "entry-link" in page


def test_other_peoples_entries_are_not_listed(world, login, make_sprint, make_task):
    sprint, task, _ = _setup(world, make_sprint, make_task)
    db.execute("INSERT INTO time_logs (task_id,user_id,hours,note,sprint_id) VALUES (?,?,?,?,?)",
               (task, world["m2"], 1, "someone elses note", sprint))
    assert "someone elses note" not in _board(login("member1@demo.com"), world)


def test_only_the_assignee_sees_the_popup(world, login, make_sprint, make_task):
    _setup(world, make_sprint, make_task)
    assert "Your entries on this task" not in _board(login("member2@demo.com"), world)
    assert "Your entries on this task" not in _board(login("manager@demo.com"), world)


def test_sprint_page_shows_them_too(world, login, make_sprint, make_task):
    sprint, _, _ = _setup(world, make_sprint, make_task)
    page = login("member1@demo.com").get(f"/sprints/{sprint}").get_data(as_text=True)
    assert "Your entries on this task" in page and "first pass" in page


def test_editing_from_the_board_returns_to_the_board_and_updates_totals(world, login, make_sprint, make_task):
    sprint, task, entry = _setup(world, make_sprint, make_task)
    client = login("member1@demo.com")
    board_url = f"/boards/{world['board']}"
    resp = client.post(f"/time_logs/{entry}/edit", data={"hours": "3.5", "note": "fixed"}, headers={"Referer": board_url})
    assert resp.status_code == 302 and resp.headers["Location"].endswith(board_url)
    assert db.query("SELECT hours FROM time_logs WHERE id=?", (entry,), one=True)["hours"] == 3.5
    assert "Logged: 3.5h" in _board(client, world)


def test_deleting_from_the_board_undoes_the_time(world, login, make_sprint, make_task):
    sprint, task, entry = _setup(world, make_sprint, make_task)
    client = login("member1@demo.com")
    client.post(f"/time_logs/{entry}/delete", headers={"Referer": f"/boards/{world['board']}"})
    assert db.query("SELECT id FROM time_logs WHERE id=?", (entry,)) == []
    page = _board(client, world)
    assert "Logged: 0.0h" in page and "Your entries on this task" not in page


def test_invalid_hours_and_other_peoples_entries_are_refused(world, login, make_sprint, make_task):
    sprint, task, entry = _setup(world, make_sprint, make_task)
    login("member1@demo.com").post(f"/time_logs/{entry}/edit", data={"hours": "99"})
    assert db.query("SELECT hours FROM time_logs WHERE id=?", (entry,), one=True)["hours"] == 2
    assert login("manager@demo.com").post(f"/time_logs/{entry}/delete").status_code == 403


def test_entries_of_a_finished_sprint_cannot_be_changed(world, login, make_sprint, make_task):
    sprint, task, entry = _setup(world, make_sprint, make_task)
    db.execute("UPDATE sprints SET status='completed' WHERE id=?", (sprint,))
    login("member1@demo.com").post(f"/time_logs/{entry}/delete")
    assert db.query("SELECT id FROM time_logs WHERE id=?", (entry,))


def test_changes_are_written_to_the_history_log(world, login, make_sprint, make_task):
    sprint, task, entry = _setup(world, make_sprint, make_task)
    login("member1@demo.com").post(f"/time_logs/{entry}/delete")
    actions = [r["action"] for r in db.query("SELECT action FROM history_log WHERE entity_id=? AND entity_type='task'", (task,))]
    assert any("deleted a time entry" in a for a in actions)
