"""FS2101-165: edit / delete your own time entries."""
import database as db
import stats


def _setup(world, make_sprint, make_task, status="active"):
    sprint = make_sprint(status=status)
    task = make_task("T", assignee=world["m1"], sprint_id=sprint, stage="in_progress")
    log = db.execute("INSERT INTO time_logs (task_id,user_id,hours,note,sprint_id) VALUES (?,?,?,?,?)",
                     (task, world["m1"], 2, "old note", sprint))
    return sprint, task, log


def _row(log):
    return db.query("SELECT * FROM time_logs WHERE id=?", (log,), one=True)


def test_author_can_edit_their_entry_and_totals_follow(world, login, make_sprint, make_task):
    sprint, task, log = _setup(world, make_sprint, make_task)
    assert login("member1@demo.com").post(f"/time_logs/{log}/edit", data={"hours": "3.5", "note": "fixed typo"}).status_code == 302
    assert (_row(log)["hours"], _row(log)["note"]) == (3.5, "fixed typo")
    assert stats.sprint_logged_hours(sprint) == 3.5


def test_author_can_delete_their_entry(world, login, make_sprint, make_task):
    sprint, task, log = _setup(world, make_sprint, make_task)
    login("member1@demo.com").post(f"/time_logs/{log}/delete")
    assert _row(log) is None and stats.sprint_logged_hours(sprint) == 0


def test_nobody_else_can_change_it_not_even_a_manager(world, login, make_sprint, make_task):
    sprint, task, log = _setup(world, make_sprint, make_task)
    for who in ("member2@demo.com", "manager@demo.com"):
        client = login(who)
        assert client.post(f"/time_logs/{log}/edit", data={"hours": "9"}).status_code == 403
        assert client.post(f"/time_logs/{log}/delete").status_code == 403
    assert _row(log)["hours"] == 2


def test_invalid_hours_are_rejected_on_edit(world, login, make_sprint, make_task):
    sprint, task, log = _setup(world, make_sprint, make_task)
    client = login("member1@demo.com")
    for bad in ("-1", "0", "nan", "30", ""):
        client.post(f"/time_logs/{log}/edit", data={"hours": bad})
    assert _row(log)["hours"] == 2


def test_entries_of_a_finished_sprint_are_frozen(world, login, make_sprint, make_task):
    sprint, task, log = _setup(world, make_sprint, make_task, status="completed")
    client = login("member1@demo.com")
    client.post(f"/time_logs/{log}/edit", data={"hours": "9"})
    client.post(f"/time_logs/{log}/delete")
    assert _row(log)["hours"] == 2


def test_changes_are_written_to_the_task_history(world, login, make_sprint, make_task):
    sprint, task, log = _setup(world, make_sprint, make_task)
    client = login("member1@demo.com")
    client.post(f"/time_logs/{log}/edit", data={"hours": "4"})
    client.post(f"/time_logs/{log}/delete")
    actions = [r["action"] for r in db.query("SELECT action FROM history_log WHERE entity_id=? AND entity_type='task'", (task,))]
    assert any("edited a time entry (2h to 4h)" in a for a in actions) and any("deleted a time entry" in a for a in actions)


def test_buttons_only_appear_on_my_own_active_entries(world, login, make_sprint, make_task):
    sprint, task, log = _setup(world, make_sprint, make_task)
    assert "Delete this time entry?" in login("member1@demo.com").get(f"/tasks/{task}").get_data(as_text=True)
    assert "Delete this time entry?" not in login("member2@demo.com").get(f"/tasks/{task}").get_data(as_text=True)
