"""FS2101-177: per-user edit rights vs view-only."""
import database as db
from tests.conftest import task_row


def _set(client, world, **choices):
    data = {f"perm_{world[k]}": v for k, v in choices.items()}
    return client.post(f"/boards/{world['board']}/permissions", data=data)


def test_default_rules_are_unchanged(world, login, make_task):
    mine = make_task("Mine", created_by=world["m1"])
    theirs = make_task("Theirs", created_by=world["m2"])
    client = login("member1@demo.com")
    assert client.post(f"/tasks/{mine}/edit", data={"title": "Mine v2"}).status_code == 302
    assert client.post(f"/tasks/{theirs}/edit", data={"title": "Hacked"}).status_code == 403
    assert client.post(f"/boards/{world['board']}/tasks", data={"title": "New"}).status_code == 302


def test_view_only_member_cannot_create_edit_or_delete(world, login, make_task):
    own = make_task("Own", created_by=world["m1"])
    _set(login("manager@demo.com"), world, m1="view")
    client = login("member1@demo.com")
    assert client.post(f"/boards/{world['board']}/tasks", data={"title": "Nope"}).status_code == 403
    assert client.post(f"/tasks/{own}/edit", data={"title": "Nope"}).status_code == 403
    assert client.post(f"/tasks/{own}/delete").status_code == 403
    assert task_row(own)["title"] == "Own" and task_row(own)["deleted_at"] is None


def test_view_only_member_can_still_work_their_own_assigned_task(world, login, make_sprint, make_task):
    sprint = make_sprint(status="active")
    tid = make_task("Assigned", assignee=world["m1"], sprint_id=sprint, stage="todo")
    _set(login("manager@demo.com"), world, m1="view")
    client = login("member1@demo.com")
    assert client.post(f"/tasks/{tid}/move", data={"to": "in_progress"}).status_code == 302
    assert client.post(f"/tasks/{tid}/log_time", data={"hours": "1"}).status_code == 302
    assert task_row(tid)["stage"] == "in_progress"


def test_can_edit_override_allows_editing_other_peoples_tasks(world, login, make_task):
    theirs = make_task("Theirs", created_by=world["m2"])
    _set(login("manager@demo.com"), world, m1="edit")
    client = login("member1@demo.com")
    assert client.post(f"/tasks/{theirs}/edit", data={"title": "Edited by m1"}).status_code == 302
    assert client.post(f"/tasks/{theirs}/delete").status_code == 302
    assert task_row(theirs)["deleted_at"] is not None


def test_only_managers_of_the_group_can_save_permissions(world, login):
    assert _set(login("member1@demo.com"), world, m2="view").status_code == 403
    assert _set(login("manager2@demo.com"), world, m2="view").status_code == 403
    assert db.query("SELECT * FROM board_permissions") == []
    assert _set(login("admin@demo.com"), world, m2="view").status_code == 302


def test_default_choice_removes_the_rule_and_bad_values_are_ignored(world, login):
    manager = login("manager@demo.com")
    _set(manager, world, m1="view", m2="edit")
    assert len(db.query("SELECT * FROM board_permissions")) == 2
    _set(manager, world, m1="default", m2="banana")
    rows = {r["user_id"]: r["can_edit"] for r in db.query("SELECT * FROM board_permissions")}
    assert rows == {world["m2"]: 1}                  # m1 reset; the invalid value for m2 changed nothing


def test_forged_user_from_another_group_is_ignored(world, login):
    outsider = db.execute("INSERT INTO users (name,email,password_hash,role,group_id) VALUES ('O','o@x.com','x','member',?)", (world["g2"],))
    login("manager@demo.com").post(f"/boards/{world['board']}/permissions", data={f"perm_{outsider}": "view"})
    assert db.query("SELECT * FROM board_permissions") == []


def test_manager_is_never_locked_out(world, login, make_task):
    tid = make_task("T")
    db.execute("INSERT INTO board_permissions (board_id,user_id,can_edit) VALUES (?,?,0)", (world["board"], world["manager"]))
    assert login("manager@demo.com").post(f"/tasks/{tid}/edit", data={"title": "Still fine"}).status_code == 302


def test_ui_hides_controls_that_would_be_refused(world, login, make_task):
    make_task("Own", created_by=world["m1"])
    _set(login("manager@demo.com"), world, m1="view")
    member_page = login("member1@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert "+ Add task" not in member_page and "Permissions" not in member_page
    assert "Edit board" not in member_page and "Regenerate tag" not in member_page
    manager_page = login("manager@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert "Permissions" in manager_page and "View only" in manager_page
