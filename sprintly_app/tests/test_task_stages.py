"""FS2101-161 / FS2101-270: To Do -> In progress -> In review -> Completed."""
from tests.conftest import task_row


def _active_task(world, make_sprint, make_task, stage="todo"):
    sprint = make_sprint(status="active")
    return make_task("Stage test", assignee=world["m1"], sprint_id=sprint, stage=stage)


def _move(client, tid, to):
    return client.post(f"/tasks/{tid}/move", data={"to": to})


def test_new_tasks_start_in_todo(world, login):
    login("manager@demo.com").post(f"/boards/{world['board']}/tasks", data={"title": "Fresh"})
    import database as db
    assert db.query("SELECT stage FROM tasks WHERE title='Fresh'", one=True)["stage"] == "todo"


def test_full_walk_through_the_stages(world, login, make_sprint, make_task):
    tid = _active_task(world, make_sprint, make_task)
    client = login("member1@demo.com")
    _move(client, tid, "in_progress")
    assert task_row(tid)["stage"] == "in_progress"
    _move(client, tid, "in_review")
    assert task_row(tid)["stage"] == "in_review"
    _move(client, tid, "completed")
    done = task_row(tid)
    assert done["stage"] == "completed" and done["completed_at"]
    _move(client, tid, "in_review")                        # reopen goes back ONE step
    reopened = task_row(tid)
    assert reopened["stage"] == "in_review" and reopened["completed_at"] is None


def test_cannot_skip_from_todo_to_completed(world, login, make_sprint, make_task):
    tid = _active_task(world, make_sprint, make_task)
    _move(login("member1@demo.com"), tid, "completed")
    assert task_row(tid)["stage"] == "todo"


def test_garbage_target_is_ignored(world, login, make_sprint, make_task):
    tid = _active_task(world, make_sprint, make_task)
    _move(login("member1@demo.com"), tid, "banana")
    assert task_row(tid)["stage"] == "todo"


def test_cannot_move_tasks_when_sprint_is_planning(world, login, make_sprint, make_task):
    sprint = make_sprint(status="planning")
    tid = make_task("Planned", assignee=world["m1"], sprint_id=sprint)
    _move(login("member1@demo.com"), tid, "in_progress")
    assert task_row(tid)["stage"] == "todo"


def test_board_shows_four_columns_with_buttons(world, login, make_sprint, make_task):
    sprint = make_sprint(status="active")
    make_task("Waiting", assignee=world["m1"], sprint_id=sprint, stage="todo")
    make_task("Doing", assignee=world["m1"], sprint_id=sprint, stage="in_progress")
    make_task("Checking", assignee=world["m1"], sprint_id=sprint, stage="in_review")
    make_task("Done", assignee=world["m1"], sprint_id=sprint, stage="completed")
    page = login("member1@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    for text in ("To Do", "In progress", "In review", "Completed", "Start", "Send to review", "Back to To Do",
                 "Mark completed", "Back to In progress", "Reopen"):
        assert text in page
