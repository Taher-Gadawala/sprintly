"""FS2101-370: drag and drop between columns uses the SAME rules as the move buttons."""
import database as db
from tests.conftest import task_row

JSON = {"X-Requested-With": "fetch", "Accept": "application/json"}


def _active(world, make_sprint, make_task, stage="todo", assignee="m1"):
    sid = make_sprint(status="active")
    tid = make_task("Card", assignee=world[assignee], sprint_id=sid, stage=stage)
    return sid, tid


def _board(client, world):
    return client.get(f"/boards/{world['board']}").get_data(as_text=True)


# ---- who gets a draggable card ----

def test_assignee_sees_their_own_card_as_draggable_but_not_someone_elses(world, login, make_sprint, make_task):
    sid = make_sprint(status="active")
    make_task("Mine", assignee=world["m1"], sprint_id=sid, stage="todo")
    make_task("Theirs", assignee=world["m2"], sprint_id=sid, stage="todo")
    html = _board(login("member1@demo.com"), world)
    assert html.count('draggable="true"') == 1
    assert 'draggable="true" data-task-id' in html.split("Mine")[0].rsplit('<div class="task-card', 1)[1]


def test_manager_can_drag_every_card(world, login, make_sprint, make_task):
    sid = make_sprint(status="active")
    make_task("A", assignee=world["m1"], sprint_id=sid)
    make_task("B", assignee=world["m2"], sprint_id=sid)
    make_task("C", sprint_id=sid)                                      # unassigned: only a manager can move it
    assert _board(login("manager@demo.com"), world).count('draggable="true"') == 3


def test_a_view_only_member_who_is_not_the_assignee_gets_no_draggable_cards(world, login, make_sprint, make_task):
    sid = make_sprint(status="active")
    make_task("A", assignee=world["m2"], sprint_id=sid)
    db.execute("INSERT INTO board_permissions (board_id,user_id,can_edit) VALUES (?,?,0)", (world["board"], world["m1"]))
    assert 'draggable="true"' not in _board(login("member1@demo.com"), world)


def test_planning_and_backlog_cards_are_never_draggable(world, login, make_sprint, make_task):
    planning = make_sprint(status="planning", name="Next")
    make_task("Backlog one", assignee=world["m1"])
    make_task("Planned one", assignee=world["m1"], sprint_id=planning)
    assert 'draggable="true"' not in _board(login("manager@demo.com"), world)


def test_cards_carry_the_stage_and_the_move_address_and_columns_are_drop_zones(world, login, make_sprint, make_task):
    sid, tid = _active(world, make_sprint, make_task, stage="in_review")
    html = _board(login("manager@demo.com"), world)
    assert f'data-task-id="{tid}" data-stage="in_review" data-move-url="/tasks/{tid}/move"' in html
    for stage in ("todo", "in_progress", "in_review", "completed"):
        assert f'data-drop-stage="{stage}"' in html


def test_buttons_stay_on_the_card_as_the_keyboard_and_touch_fallback(world, login, make_sprint, make_task):
    _active(world, make_sprint, make_task, stage="todo")
    html = _board(login("member1@demo.com"), world)
    assert ">Start</button>" in html


def test_the_script_is_loaded_on_every_page(world, login):
    assert "js/dragdrop.js" in login("manager@demo.com").get("/").get_data(as_text=True)


# ---- the move request that the script sends ----

def test_json_move_succeeds_and_changes_the_stage(world, login, make_sprint, make_task):
    sid, tid = _active(world, make_sprint, make_task)
    resp = login("member1@demo.com").post(f"/tasks/{tid}/move", data={"to": "in_progress"}, headers=JSON)
    assert resp.status_code == 200 and resp.get_json() == {"ok": True, "stage": "in_progress"}
    assert task_row(tid)["stage"] == "in_progress"


def test_json_move_records_the_history_like_a_button_press(world, login, make_sprint, make_task):
    sid, tid = _active(world, make_sprint, make_task)
    login("member1@demo.com").post(f"/tasks/{tid}/move", data={"to": "in_progress"}, headers=JSON)
    assert db.query("SELECT 1 FROM history_log WHERE entity_id=? AND action LIKE 'moved from todo to in progress%'", (tid,), one=True)


def test_json_move_cannot_skip_a_stage(world, login, make_sprint, make_task):
    sid, tid = _active(world, make_sprint, make_task, stage="todo")
    resp = login("member1@demo.com").post(f"/tasks/{tid}/move", data={"to": "completed"}, headers=JSON)
    assert resp.status_code == 409 and resp.get_json()["ok"] is False and "not allowed" in resp.get_json()["error"]
    assert task_row(tid)["stage"] == "todo"


def test_json_move_to_an_unknown_stage_is_refused(world, login, make_sprint, make_task):
    sid, tid = _active(world, make_sprint, make_task)
    resp = login("member1@demo.com").post(f"/tasks/{tid}/move", data={"to": "banana"}, headers=JSON)
    assert resp.status_code == 409 and task_row(tid)["stage"] == "todo"


def test_someone_else_cannot_move_the_card_by_json_either(world, login, make_sprint, make_task):
    sid, tid = _active(world, make_sprint, make_task, assignee="m1")
    resp = login("member2@demo.com").post(f"/tasks/{tid}/move", data={"to": "in_progress"}, headers=JSON)
    assert resp.status_code == 403 and task_row(tid)["stage"] == "todo"


def test_manager_can_move_someone_elses_card_and_it_is_logged_as_an_override(world, login, make_sprint, make_task):
    sid, tid = _active(world, make_sprint, make_task, assignee="m1")
    resp = login("manager@demo.com").post(f"/tasks/{tid}/move", data={"to": "in_progress"}, headers=JSON)
    assert resp.status_code == 200
    assert db.query("SELECT 1 FROM history_log WHERE entity_id=? AND action LIKE '%manager override%'", (tid,), one=True)


def test_json_move_is_refused_after_the_sprint_is_completed(world, login, make_sprint, make_task):
    sid = make_sprint(status="completed")
    tid = make_task("Old", assignee=world["m1"], sprint_id=sid, stage="todo")
    resp = login("manager@demo.com").post(f"/tasks/{tid}/move", data={"to": "in_progress"}, headers=JSON)
    assert resp.status_code == 409 and "active" in resp.get_json()["error"]


def test_json_move_still_needs_the_csrf_token(csrf_app):
    resp = csrf_app.test_client().post("/tasks/1/move", data={"to": "in_progress"}, headers=JSON)
    assert resp.status_code == 400


def test_the_normal_form_post_still_redirects(world, login, make_sprint, make_task):
    sid, tid = _active(world, make_sprint, make_task)
    resp = login("member1@demo.com").post(f"/tasks/{tid}/move", data={"to": "in_progress"})
    assert resp.status_code == 302 and task_row(tid)["stage"] == "in_progress"


def test_completing_by_json_sets_completed_at_and_reopening_clears_it(world, login, make_sprint, make_task):
    sid, tid = _active(world, make_sprint, make_task, stage="in_review")
    client = login("member1@demo.com")
    client.post(f"/tasks/{tid}/move", data={"to": "completed"}, headers=JSON)
    assert task_row(tid)["completed_at"] is not None
    client.post(f"/tasks/{tid}/move", data={"to": "in_review"}, headers=JSON)
    assert task_row(tid)["completed_at"] is None


# ---- the script itself (checked as text; the browser behaviour is in the manual test plan) ----

def test_script_uses_the_same_one_step_rule_as_the_server():
    import os, re
    from blueprints.tasks import ALLOWED_MOVES
    js = open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "js", "dragdrop.js")).read()
    order = re.search(r"var ORDER = \[(.*?)\]", js).group(1).replace("'", "").replace(" ", "").split(",")
    one_step = {(order[i], order[j]) for i in range(len(order)) for j in range(len(order)) if abs(i - j) == 1}
    assert one_step == ALLOWED_MOVES
    for needed in ("X-CSRF-Token", "putBack", "dragstart", "dragover", "drop", "X-Requested-With"):
        assert needed in js
