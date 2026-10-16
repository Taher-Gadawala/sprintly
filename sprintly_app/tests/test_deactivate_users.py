"""FS2101-49: deactivating and reactivating accounts."""
import pytest

import accounts
import database as db
import invites
import mailer
from tests.conftest import PASSWORD, task_row


def _user(uid):
    return db.query("SELECT * FROM users WHERE id=?", (uid,), one=True)


def _history(entity_type, entity_id):
    return [r["action"] for r in db.query(
        "SELECT action FROM history_log WHERE entity_type=? AND entity_id=? ORDER BY id", (entity_type, entity_id))]


def _outbox(monkeypatch):
    box = []
    monkeypatch.setattr(mailer, "send_email", lambda to, subject, body: box.append((to, subject, body)) or True)
    return box


def _deactivate(client, uid):
    return client.post(f"/team/{uid}/deactivate", follow_redirects=True)


# ---- who may do it ----

def test_admin_can_change_anyone_but_themselves(world):
    admin, manager = _user(world["admin"]), _user(world["manager"])
    assert accounts.can_change(admin, manager)[0]
    assert accounts.can_change(admin, _user(world["m1"]))[0]
    allowed, reason = accounts.can_change(admin, admin)
    assert not allowed and "own account" in reason


def test_manager_can_change_only_members_of_groups_they_manage(world):
    manager = _user(world["manager"])
    assert accounts.can_change(manager, _user(world["m1"]))[0]
    assert not accounts.can_change(manager, _user(world["other_manager"]))[0]       # another manager
    assert not accounts.can_change(manager, _user(world["admin"]))[0]
    outsider = db.execute("INSERT INTO users (name,email,password_hash,role,group_id) VALUES ('Out','out@demo.com','x','member',?)",
                          (world["g2"],))
    assert not accounts.can_change(manager, _user(outsider))[0]                     # member of a group they do not manage


def test_members_get_403_on_both_routes(world, login):
    client = login("member1@demo.com")
    assert client.post(f"/team/{world['m2']}/deactivate").status_code == 403
    assert client.post(f"/team/{world['m2']}/reactivate").status_code == 403
    assert _user(world["m2"])["status"] == "active"


def test_manager_of_another_group_gets_403(world, login):
    assert login("manager2@demo.com").post(f"/team/{world['m1']}/deactivate").status_code == 403
    assert _user(world["m1"])["status"] == "active"


def test_manager_cannot_deactivate_an_admin_or_manager(world, login):
    client = login("manager@demo.com")
    assert client.post(f"/team/{world['admin']}/deactivate").status_code == 403
    assert client.post(f"/team/{world['other_manager']}/deactivate").status_code == 403


def test_unknown_user_is_404(world, login):
    assert login("admin@demo.com").post("/team/9999/deactivate").status_code == 404


def test_nobody_can_deactivate_themselves(world, login):
    page = _deactivate(login("admin@demo.com"), world["admin"]).get_data(as_text=True)
    assert "own account" in page
    assert _user(world["admin"])["status"] == "active"


def test_last_active_admin_guard(world, login):
    from tests.conftest import _add_user
    second = _add_user("Second Admin", "second@demo.com", "admin")
    assert not accounts.last_active_admin(_user(world["admin"]))             # two active admins
    _deactivate(login("second@demo.com"), world["admin"])
    assert _user(world["admin"])["status"] == "deactivated"
    assert accounts.last_active_admin(_user(second))                         # now the only one left
    assert not accounts.last_active_admin(_user(world["manager"]))           # only admins count


# ---- what deactivating does ----

def test_deactivate_sets_status_and_time(world, login):
    _deactivate(login("manager@demo.com"), world["m1"])
    u = _user(world["m1"])
    assert u["status"] == "deactivated" and u["deactivated_at"]
    assert "deactivated" in _history("user", world["m1"])


def test_open_tasks_are_unassigned_and_finished_ones_keep_their_owner(world, login, make_sprint, make_task):
    sid = make_sprint(status="active", scrum_master=world["m2"])
    todo = make_task("A", assignee=world["m1"], sprint_id=sid, stage="todo")
    review = make_task("B", assignee=world["m1"], sprint_id=sid, stage="in_review")
    backlog = make_task("C", assignee=world["m1"])
    done = make_task("D", assignee=world["m1"], sprint_id=sid, stage="completed")
    other = make_task("E", assignee=world["m2"], sprint_id=sid, stage="todo")
    _deactivate(login("manager@demo.com"), world["m1"])
    assert [task_row(t)["assignee_id"] for t in (todo, review, backlog)] == [None, None, None]
    assert task_row(done)["assignee_id"] == world["m1"]
    assert task_row(other)["assignee_id"] == world["m2"]
    assert any("unassigned because Sam Developer was deactivated" in a for a in _history("task", todo))


def test_the_flash_message_counts_what_changed(world, login, make_sprint, make_task):
    sid = make_sprint(status="active", scrum_master=world["m2"])
    make_task("A", assignee=world["m1"], sprint_id=sid)
    make_task("B", assignee=world["m1"], sprint_id=sid)
    page = _deactivate(login("manager@demo.com"), world["m1"]).get_data(as_text=True)
    assert "2 open tasks unassigned" in page


def test_scrum_master_role_is_cleared_on_planning_and_active_sprints_only(world, login, make_sprint):
    planning = make_sprint(status="planning", scrum_master=world["m1"], name="Plan")
    active = make_sprint(status="active", scrum_master=world["m1"], name="Run")
    finished = make_sprint(status="completed", scrum_master=world["m1"], name="Old")
    _deactivate(login("manager@demo.com"), world["m1"])
    sm = lambda sid: db.query("SELECT scrum_master_id FROM sprints WHERE id=?", (sid,), one=True)["scrum_master_id"]
    assert sm(planning) is None and sm(active) is None
    assert sm(finished) == world["m1"]                              # history is not rewritten
    assert any("Scrum Master cleared" in a for a in _history("sprint", active))


def test_sprint_membership_is_recalculated(world, login, make_sprint, make_task):
    sid = make_sprint(status="active", scrum_master=world["m2"])
    make_task("A", assignee=world["m1"], sprint_id=sid)
    db.execute("INSERT OR IGNORE INTO sprint_members (sprint_id,user_id) VALUES (?,?)", (sid, world["m1"]))
    _deactivate(login("manager@demo.com"), world["m1"])
    members = {r["user_id"] for r in db.query("SELECT user_id FROM sprint_members WHERE sprint_id=?", (sid,))}
    assert world["m1"] not in members and world["m2"] in members


def test_time_logged_in_a_sprint_keeps_that_person_on_it(world, login, make_sprint, make_task):
    sid = make_sprint(status="active", scrum_master=world["m2"])
    t = make_task("A", assignee=world["m1"], sprint_id=sid)
    db.execute("INSERT INTO time_logs (task_id, sprint_id, user_id, hours) VALUES (?,?,?,?)", (t, sid, world["m1"], 3))
    _deactivate(login("manager@demo.com"), world["m1"])
    assert db.query("SELECT COUNT(*) n FROM time_logs WHERE user_id=?", (world["m1"],), one=True)["n"] == 1     # work is kept
    members = {r["user_id"] for r in db.query("SELECT user_id FROM sprint_members WHERE sprint_id=?", (sid,))}
    assert world["m1"] in members


def test_unused_invite_and_reset_links_stop_working(world, login):
    token = invites.create_invite(world["m1"])
    import resets
    reset = resets.create(world["m1"])
    _deactivate(login("manager@demo.com"), world["m1"])
    assert invites.find_pending_user(token) is None
    assert resets.find_valid(reset) is None


def test_deactivating_twice_does_not_repeat_the_work(world, login):
    client = login("manager@demo.com")
    _deactivate(client, world["m1"])
    page = _deactivate(client, world["m1"]).get_data(as_text=True)
    assert "already deactivated" in page
    assert _history("user", world["m1"]).count("deactivated") == 1


# ---- blocking ----

def test_login_with_the_right_password_says_the_account_is_deactivated(world, login, app):
    _deactivate(login("manager@demo.com"), world["m1"])
    resp = app.test_client().post("/login", data={"email": "member1@demo.com", "password": PASSWORD})
    assert resp.status_code == 403 and "has been deactivated" in resp.get_data(as_text=True)


def test_login_with_a_wrong_password_stays_generic(world, login, app):
    _deactivate(login("manager@demo.com"), world["m1"])
    page = app.test_client().post("/login", data={"email": "member1@demo.com", "password": "wrong"}).get_data(as_text=True)
    assert "Incorrect email or password" in page and "deactivated" not in page


def test_someone_already_logged_in_is_logged_out_on_the_next_request(world, login):
    victim = login("member1@demo.com")
    assert victim.get("/").status_code in (200, 302)
    assert victim.get(f"/boards/{world['board']}").status_code == 200
    _deactivate(login("manager@demo.com"), world["m1"])
    resp = victim.get(f"/boards/{world['board']}")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]
    with victim.session_transaction() as s:
        assert "user_id" not in s


def test_a_deactivated_person_cannot_use_json_routes_either(world, login, make_sprint):
    sid = make_sprint(status="active", scrum_master=world["m2"])
    victim = login("member1@demo.com")
    _deactivate(login("manager@demo.com"), world["m1"])
    assert victim.get(f"/sprints/{sid}/burndown.json").status_code == 302


def test_forgot_password_sends_nothing_to_a_deactivated_account(world, login, app, monkeypatch):
    box = _outbox(monkeypatch)
    _deactivate(login("manager@demo.com"), world["m1"])
    box.clear()
    app.test_client().post("/forgot", data={"email": "member1@demo.com"})
    assert box == []


def test_they_disappear_from_assignee_and_scrum_master_lists(world, login, make_sprint):
    make_sprint(status="planning")
    _deactivate(login("manager@demo.com"), world["m1"])
    page = login("manager@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert "Sam Developer" not in page and "Priya Designer" in page


def test_a_forged_assignee_id_for_a_deactivated_person_is_refused(world, login, make_task):
    _deactivate(login("manager@demo.com"), world["m1"])
    client = login("manager@demo.com")
    assert client.post(f"/boards/{world['board']}/tasks", data={"title": "X", "assignee_id": str(world["m1"])}).status_code == 400
    t = make_task("Y")
    assert client.post(f"/tasks/{t}/edit", data={"title": "Y", "assignee_id": str(world["m1"])}).status_code == 400


def test_a_forged_assignee_from_another_group_is_refused_on_create(world, login):
    assert login("manager@demo.com").post(
        f"/boards/{world['board']}/tasks", data={"title": "X", "assignee_id": str(world["other_manager"])}).status_code == 400


def test_a_junk_assignee_id_is_refused_on_create(world, login):
    assert login("manager@demo.com").post(
        f"/boards/{world['board']}/tasks", data={"title": "X", "assignee_id": "abc"}).status_code == 400


def test_a_valid_assignee_still_works_on_create(world, login):
    resp = login("manager@demo.com").post(f"/boards/{world['board']}/tasks", data={"title": "Fine", "assignee_id": str(world["m2"])})
    assert resp.status_code == 302
    assert db.query("SELECT assignee_id FROM tasks WHERE title='Fine'", one=True)["assignee_id"] == world["m2"]


def test_editing_a_finished_task_whose_owner_was_deactivated_keeps_the_owner(world, login, make_sprint, make_task):
    sid = make_sprint(status="active", scrum_master=world["m2"])
    done = make_task("Done", assignee=world["m1"], sprint_id=sid, stage="completed")
    client = login("manager@demo.com")
    _deactivate(client, world["m1"])
    page = client.get(f"/boards/{world['board']}").get_data(as_text=True)
    assert "Sam Developer (deactivated)" in page
    resp = client.post(f"/tasks/{done}/edit", data={"title": "Done v2", "assignee_id": str(world["m1"])})
    assert resp.status_code == 302
    assert task_row(done)["assignee_id"] == world["m1"] and task_row(done)["title"] == "Done v2"


def test_a_sprint_without_a_scrum_master_cannot_start_and_the_board_still_renders(world, login, make_sprint, make_task):
    sid = make_sprint(status="planning", scrum_master=world["m1"])
    make_task("T", sprint_id=sid)
    client = login("manager@demo.com")
    _deactivate(client, world["m1"])
    assert client.get(f"/boards/{world['board']}").status_code == 200
    assert client.get(f"/sprints/{sid}").status_code in (200, 302)
    page = client.post(f"/sprints/{sid}/start", follow_redirects=True).get_data(as_text=True)
    assert "Assign a Scrum Master" in page


def test_adding_the_email_of_a_deactivated_person_points_to_reactivate(world, login, monkeypatch):
    _outbox(monkeypatch)
    client = login("manager@demo.com")
    _deactivate(client, world["m1"])
    page = client.post("/team/create", data={"name": "Sam", "email": "member1@demo.com", "role": "member",
                                             "group_id": str(world["g1"])}, follow_redirects=True).get_data(as_text=True)
    assert "deactivated account" in page and "Reactivate" in page


def test_resend_invite_is_refused_for_a_deactivated_person(world, login):
    client = login("manager@demo.com")
    _deactivate(client, world["m1"])
    assert "Reactivate it first" in client.post(f"/team/{world['m1']}/resend", follow_redirects=True).get_data(as_text=True)


# ---- reactivating ----

def test_reactivate_restores_login_but_not_old_tasks(world, login, app, make_task):
    t = make_task("Mine", assignee=world["m1"])
    client = login("manager@demo.com")
    _deactivate(client, world["m1"])
    page = client.post(f"/team/{world['m1']}/reactivate", follow_redirects=True).get_data(as_text=True)
    assert "reactivated" in page
    u = _user(world["m1"])
    assert u["status"] == "active" and u["deactivated_at"] is None
    assert app.test_client().post("/login", data={"email": "member1@demo.com", "password": PASSWORD}).status_code == 302
    assert task_row(t)["assignee_id"] is None
    assert _history("user", world["m1"]) == ["deactivated", "reactivated"]


def test_reactivating_someone_who_never_set_a_password_sends_a_new_invite(world, login, monkeypatch):
    box = _outbox(monkeypatch)
    client = login("manager@demo.com")
    client.post("/team/create", data={"name": "New Person", "email": "new@example.com", "role": "member", "group_id": str(world["g1"])})
    new = db.query("SELECT id FROM users WHERE email='new@example.com'", one=True)["id"]
    _deactivate(client, new)
    box.clear()
    client.post(f"/team/{new}/reactivate")
    assert _user(new)["status"] == "pending"
    assert len(box) == 1 and "/invite/" in box[0][2]


def test_reactivating_an_active_person_changes_nothing(world, login):
    page = login("manager@demo.com").post(f"/team/{world['m1']}/reactivate", follow_redirects=True).get_data(as_text=True)
    assert "is not deactivated" in page
    assert _history("user", world["m1"]) == []


def test_manager_cannot_reactivate_outside_their_group(world, login):
    _deactivate(login("admin@demo.com"), world["m1"])
    assert login("manager2@demo.com").post(f"/team/{world['m1']}/reactivate").status_code == 403


# ---- the Team page ----

def test_team_page_shows_buttons_with_the_open_task_count(world, login, make_task):
    make_task("A", assignee=world["m1"])
    make_task("B", assignee=world["m1"])
    page = login("manager@demo.com").get("/team").get_data(as_text=True)
    assert f"/team/{world['m1']}/deactivate" in page
    assert "2 open tasks will become unassigned" in page
    assert "They have no open tasks" in page                       # Priya has none


def test_one_open_task_is_not_pluralised(world, login, make_task):
    make_task("A", assignee=world["m1"])
    assert "1 open task will become unassigned" in login("manager@demo.com").get("/team").get_data(as_text=True)


def test_no_button_for_yourself_or_people_you_cannot_change(world, login):
    page = login("manager@demo.com").get("/team").get_data(as_text=True)
    assert f"/team/{world['manager']}/deactivate" not in page
    admin_page = login("admin@demo.com").get("/team").get_data(as_text=True)
    assert f"/team/{world['admin']}/deactivate" not in admin_page
    assert f"/team/{world['manager']}/deactivate" in admin_page


def test_team_page_shows_deactivated_people_with_a_reactivate_button(world, login):
    client = login("manager@demo.com")
    _deactivate(client, world["m1"])
    page = client.get("/team").get_data(as_text=True)
    assert "badge-user-deactivated" in page and f"/team/{world['m1']}/reactivate" in page


def test_the_buttons_need_a_csrf_token(world, csrf_app):
    assert csrf_app.test_client().post("/team/1/deactivate").status_code in (302, 400, 403)


def test_confirm_text_mentions_scrum_master_roles(world, login, make_sprint):
    make_sprint(status="active", scrum_master=world["m1"], name="Run")
    make_sprint(status="planning", scrum_master=world["m1"], name="Plan")
    make_sprint(status="completed", scrum_master=world["m1"], name="Old")          # history: not counted
    page = login("manager@demo.com").get("/team").get_data(as_text=True)
    assert "no longer be Scrum Master of 2 sprints" in page
