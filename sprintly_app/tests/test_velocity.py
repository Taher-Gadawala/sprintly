"""FS2101-160 / 310: velocity of completed sprints, its chart data, and the board page's chart card."""
import pytest

import database as db
import velocity


def _done_sprint(world, make_sprint, make_task, name, done=(), open_=(), when="2026-01-14 10:00:00"):
    """A completed sprint holding finished tasks (hours in `done`) and unfinished ones (`open_`)."""
    sid = make_sprint(status="completed", name=name)
    db.execute("UPDATE sprints SET completed_at = ? WHERE id = ?", (when, sid))
    for h in done:
        make_task(f"{name} done {h}", sprint_id=sid, stage="completed", expected_hours=h)
    for h in open_:
        make_task(f"{name} open {h}", sprint_id=sid, stage="todo", expected_hours=h)
    return sid


# ---- the calculation ----

def test_planned_is_every_task_and_completed_is_only_finished_tasks(world, make_sprint, make_task):
    _done_sprint(world, make_sprint, make_task, "S1", done=(8, 6), open_=(4,))
    data = velocity.board_velocity(world["board"])
    assert data["sprints"] == [{"sprint_id": 1, "name": "S1", "planned": 18, "completed": 14, "tasks_done": 2}]
    assert data["average"] == 14


def test_average_is_the_mean_of_finished_hours(world, make_sprint, make_task):
    _done_sprint(world, make_sprint, make_task, "S1", done=(14,), when="2026-01-14 10:00:00")
    _done_sprint(world, make_sprint, make_task, "S2", done=(24,), when="2026-02-14 10:00:00")
    _done_sprint(world, make_sprint, make_task, "S3", done=(12,), when="2026-03-14 10:00:00")
    data = velocity.board_velocity(world["board"])
    assert [p["name"] for p in data["sprints"]] == ["S1", "S2", "S3"]        # oldest first
    assert data["average"] == 16.7


def test_only_the_last_six_completed_sprints_are_used(world, make_sprint, make_task):
    for i in range(1, 9):
        _done_sprint(world, make_sprint, make_task, f"S{i}", done=(i,), when=f"2026-0{i}-10 10:00:00")
    data = velocity.board_velocity(world["board"])
    assert [p["name"] for p in data["sprints"]] == ["S3", "S4", "S5", "S6", "S7", "S8"]
    assert data["average"] == 5.5


def test_running_and_planning_sprints_are_not_counted(world, make_sprint, make_task):
    _done_sprint(world, make_sprint, make_task, "Finished", done=(5,))
    active = make_sprint(status="active", name="Running")
    make_task("busy", sprint_id=active, stage="completed", expected_hours=9)
    make_sprint(status="planning", name="Next")
    assert [p["name"] for p in velocity.board_velocity(world["board"])["sprints"]] == ["Finished"]


def test_no_completed_sprints_gives_an_empty_list_and_no_average(world, make_sprint):
    make_sprint(status="active")
    assert velocity.board_velocity(world["board"]) == {"sprints": [], "average": None}


def test_completed_sprint_with_no_tasks_counts_as_zero(world, make_sprint):
    _done_sprint(world, make_sprint, lambda *a, **k: None, "Empty")
    data = velocity.board_velocity(world["board"])
    assert data["sprints"][0]["completed"] == 0 and data["average"] == 0


def test_deleted_tasks_and_missing_estimates_do_not_break_the_numbers(world, make_sprint, make_task):
    sid = _done_sprint(world, make_sprint, make_task, "S1", done=(6,))
    gone = make_task("gone", sprint_id=sid, stage="completed", expected_hours=50)
    db.execute("UPDATE tasks SET deleted_at = datetime('now') WHERE id = ?", (gone,))
    unestimated = make_task("no estimate", sprint_id=sid, stage="completed", expected_hours=None)
    assert unestimated
    assert velocity.board_velocity(world["board"])["sprints"][0]["completed"] == 6


def test_tasks_carried_to_the_next_sprint_count_for_the_sprint_that_finished_them(world, make_sprint, make_task):
    s1 = _done_sprint(world, make_sprint, make_task, "S1", done=(8,))
    carried = make_task("moved on", sprint_id=None, stage="in_progress", expected_hours=5)
    db.execute("INSERT INTO sprint_carryover (task_id, from_sprint_id, to_sprint_id) VALUES (?, ?, NULL)", (carried, s1))
    point = velocity.board_velocity(world["board"])["sprints"][0]
    assert (point["planned"], point["completed"]) == (13, 8)


def test_other_boards_are_not_mixed_in(world, make_sprint, make_task):
    _done_sprint(world, make_sprint, make_task, "Mine", done=(5,))
    other = db.execute("INSERT INTO boards (group_id,name,tag,created_by) VALUES (?,?,?,?)",
                       (world["g1"], "Other board", "OTH-100", world["manager"]))
    db.execute("INSERT INTO sprints (board_id,name,status,completed_at) VALUES (?,?,?,?)",
               (other, "Theirs", "completed", "2026-01-01 00:00:00"))
    assert [p["name"] for p in velocity.board_velocity(world["board"])["sprints"]] == ["Mine"]
    assert [p["name"] for p in velocity.board_velocity(other)["sprints"]] == ["Theirs"]


# ---- the chart data route ----

def test_json_route_returns_the_numbers(world, login, make_sprint, make_task):
    _done_sprint(world, make_sprint, make_task, "S1", done=(8, 6), open_=(4,))
    resp = login("member1@demo.com").get(f"/boards/{world['board']}/velocity.json")
    assert resp.status_code == 200 and resp.is_json
    assert resp.get_json()["average"] == 14
    assert resp.get_json()["sprints"][0]["planned"] == 18


def test_json_route_needs_a_login(world, app):
    assert app.test_client().get(f"/boards/{world['board']}/velocity.json").status_code == 302


def test_json_route_is_closed_to_other_groups(world, login):
    assert login("manager2@demo.com").get(f"/boards/{world['board']}/velocity.json").status_code == 403


def test_json_route_for_a_missing_board_is_404(world, login):
    assert login("manager@demo.com").get("/boards/9999/velocity.json").status_code == 404


# ---- the card on the board page ----

def test_board_page_has_the_chart_card_pointing_at_the_data_route(world, login):
    page = login("member1@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert 'id="velocityCard"' in page
    assert f'data-url="/boards/{world["board"]}/velocity.json"' in page
    assert "js/velocity.js" in page and "js/chart.umd.js" in page
    assert 'aria-label="Velocity chart"' in page                     # screen readers get a label
    assert "Show the numbers as a table" in page                     # and the numbers as text


def test_card_is_there_even_with_no_sprints(world, login):
    assert 'id="velocityCard"' in login("member1@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)


@pytest.mark.parametrize("sentence", [
    "No completed sprints yet",
    "could not be loaded",
    "could not load, but the numbers are in the table",
])
def test_script_has_a_message_for_no_data_failed_load_and_missing_chart_library(client_static, sentence):
    assert sentence in client_static


@pytest.fixture
def client_static():
    import os
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "js", "velocity.js")
    with open(path, encoding="utf-8") as f:
        return f.read()


def test_script_writes_sprint_names_as_text_not_html(client_static):
    assert "textContent = value" in client_static
