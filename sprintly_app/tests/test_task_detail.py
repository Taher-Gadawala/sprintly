"""FS2101-164: the task detail page."""
import database as db


def _task(make_sprint, make_task, world):
    sprint = make_sprint(status="active")
    tid = make_task("Build login", assignee=world["m1"], sprint_id=sprint, description="Use the invite flow", expected_hours=5)
    db.execute("INSERT INTO time_logs (task_id,user_id,hours,note,sprint_id) VALUES (?,?,?,?,?)",
               (tid, world["m1"], 2.5, "first pass", sprint))
    db.log_history("task", tid, "Build login", "created", world["manager"], world["g1"])
    return tid


def test_detail_page_shows_everything(world, login, make_sprint, make_task):
    tid = _task(make_sprint, make_task, world)
    page = login("member2@demo.com").get(f"/tasks/{tid}").get_data(as_text=True)
    for expected in ("Build login", "Use the invite flow", "Sam Developer", "first pass", "2.50h", "created"):
        assert expected in page


def test_person_from_another_group_cannot_open_it(world, login, make_sprint, make_task):
    tid = _task(make_sprint, make_task, world)
    assert login("manager2@demo.com").get(f"/tasks/{tid}").status_code == 403


def test_deleted_task_is_404(world, login, make_task):
    tid = make_task("Gone")
    db.execute("UPDATE tasks SET deleted_at=datetime('now') WHERE id=?", (tid,))
    assert login("manager@demo.com").get(f"/tasks/{tid}").status_code == 404


def test_board_cards_link_to_detail(world, login, make_task):
    tid = make_task("Linked task")
    page = login("manager@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert f"/tasks/{tid}" in page
