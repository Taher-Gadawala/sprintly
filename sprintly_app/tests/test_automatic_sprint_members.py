"""FS2101-355: sprint members follow the tasks, the time entries and the Scrum Master."""
import importlib.util
import os

import database as db
import sprint_members
from tests.conftest import future

JSON = {"X-Requested-With": "fetch"}


def _members(sprint):
    return {r["user_id"] for r in db.query("SELECT user_id FROM sprint_members WHERE sprint_id=?", (sprint,))}


def _empty_sprint(world, make_sprint, status="planning", sm=None):
    """make_sprint pre-fills m1..m3 (old behaviour); start from a clean list instead."""
    sid = make_sprint(status=status, scrum_master=world[sm] if sm else None)
    db.execute("DELETE FROM sprint_members WHERE sprint_id=?", (sid,))
    return sid


# ---- the three rules ----

def test_assigning_a_task_to_a_sprint_adds_the_assignee(world, login, make_sprint, make_task):
    sid = _empty_sprint(world, make_sprint)
    tid = make_task("Work", assignee=world["m2"])
    login("manager@demo.com").post(f"/tasks/{tid}/assign_sprint", data={"sprint_id": str(sid)})
    assert _members(sid) == {world["m2"]}


def test_two_tasks_for_one_person_make_one_member(world, login, make_sprint, make_task):
    sid = _empty_sprint(world, make_sprint)
    client = login("manager@demo.com")
    for title in ("a", "b"):
        client.post(f"/tasks/{make_task(title, assignee=world['m1'])}/assign_sprint", data={"sprint_id": str(sid)})
    assert _members(sid) == {world["m1"]}


def test_changing_the_assignee_moves_the_membership(world, login, make_sprint, make_task):
    sid = _empty_sprint(world, make_sprint)
    tid = make_task("Work", assignee=world["m1"], sprint_id=sid)
    sprint_members.sync(sid)
    assert _members(sid) == {world["m1"]}
    login("manager@demo.com").post(f"/tasks/{tid}/edit", data={"title": "Work", "assignee_id": str(world["m3"])})
    assert _members(sid) == {world["m3"]}


def test_unassigning_removes_the_person_unless_they_have_other_work(world, login, make_sprint, make_task):
    sid = _empty_sprint(world, make_sprint)
    t1 = make_task("one", assignee=world["m1"], sprint_id=sid)
    make_task("two", assignee=world["m1"], sprint_id=sid)
    sprint_members.sync(sid)
    client = login("manager@demo.com")
    client.post(f"/tasks/{t1}/edit", data={"title": "one", "assignee_id": ""})
    assert _members(sid) == {world["m1"]}                      # still has task two
    client.post(f"/tasks/{db.query('SELECT id FROM tasks WHERE title=?', ('two',), one=True)['id']}/edit",
                data={"title": "two", "assignee_id": ""})
    assert _members(sid) == set()


def test_sending_a_task_back_to_the_backlog_removes_its_assignee(world, login, make_sprint, make_task):
    sid = _empty_sprint(world, make_sprint)
    tid = make_task("Work", assignee=world["m2"], sprint_id=sid)
    sprint_members.sync(sid)
    login("manager@demo.com").post(f"/tasks/{tid}/remove_from_sprint")
    assert _members(sid) == set()


def test_deleting_a_task_removes_its_assignee(world, login, make_sprint, make_task):
    sid = _empty_sprint(world, make_sprint)
    tid = make_task("Work", assignee=world["m2"], sprint_id=sid)
    sprint_members.sync(sid)
    login("manager@demo.com").post(f"/tasks/{tid}/delete")
    assert _members(sid) == set()


def test_the_scrum_master_is_always_a_member(world, login, make_sprint):
    client = login("manager@demo.com")
    client.post(f"/boards/{world['board']}/sprints", data={"name": "New", "scrum_master_id": str(world["m3"]), "end_date": future(7)})
    sid = db.query("SELECT id FROM sprints WHERE name='New'", one=True)["id"]
    assert _members(sid) == {world["m3"]}
    client.post(f"/sprints/{sid}/edit", data={"name": "New", "scrum_master_id": str(world["m1"])})
    assert _members(sid) == {world["m1"]}


def test_logged_time_keeps_a_person_on_the_sprint_after_they_are_unassigned(world, login, make_sprint, make_task):
    sid = _empty_sprint(world, make_sprint, status="active")
    tid = make_task("Work", assignee=world["m1"], sprint_id=sid, stage="in_progress")
    login("member1@demo.com").post(f"/tasks/{tid}/log_time", data={"hours": "2"})
    assert _members(sid) == {world["m1"]}
    login("manager@demo.com").post(f"/tasks/{tid}/edit", data={"title": "Work", "assignee_id": str(world["m2"])})
    assert _members(sid) == {world["m1"], world["m2"]}          # m1 logged hours, m2 owns the task


def test_deleting_the_only_time_entry_drops_a_person_with_no_other_link(world, login, make_sprint, make_task):
    sid = _empty_sprint(world, make_sprint, status="active")
    tid = make_task("Work", assignee=world["m1"], sprint_id=sid, stage="in_progress")
    client = login("member1@demo.com")
    client.post(f"/tasks/{tid}/log_time", data={"hours": "1"})
    db.execute("UPDATE tasks SET assignee_id=? WHERE id=?", (world["m2"], tid))
    log_id = db.query("SELECT id FROM time_logs WHERE task_id=?", (tid,), one=True)["id"]
    client.post(f"/time_logs/{log_id}/delete")
    assert _members(sid) == {world["m2"]}


def test_a_completed_sprints_member_list_is_frozen(world, login, make_sprint, make_task):
    sid = _empty_sprint(world, make_sprint, status="completed")
    db.execute("INSERT INTO sprint_members VALUES (?,?)", (sid, world["m3"]))
    sprint_members.sync(sid)
    assert _members(sid) == {world["m3"]}


def test_completing_a_sprint_adds_carried_over_assignees_to_the_next_sprint(world, login, make_sprint, make_task):
    active = _empty_sprint(world, make_sprint, status="active")
    nxt = _empty_sprint(world, make_sprint, status="planning")
    make_task("Left over", assignee=world["m2"], sprint_id=active, stage="in_progress")
    login("manager@demo.com").post(f"/sprints/{active}/complete", data={"carry": "next"})
    assert _members(nxt) == {world["m2"]}


def test_sync_ignores_missing_sprints_and_none(app):
    sprint_members.sync(None)
    sprint_members.sync(99999)


# ---- the manual way is gone ----

def test_add_and_remove_member_routes_no_longer_exist(world, login, make_sprint):
    sid = make_sprint(status="planning", scrum_master=world["m1"])
    client = login("manager@demo.com")
    assert client.post(f"/sprints/{sid}/members", data={"user_id": str(world["m3"])}).status_code in (404, 405)
    assert client.post(f"/sprints/{sid}/members/{world['m3']}/remove").status_code == 404


def test_pages_have_no_add_or_remove_member_controls(world, login, make_sprint, make_task):
    sid = make_sprint(status="planning", scrum_master=world["m1"])
    make_task("Planned", assignee=world["m2"], sprint_id=sid)
    client = login("manager@demo.com")
    for url in (f"/boards/{world['board']}", f"/sprints/{sid}"):
        html = client.get(url, follow_redirects=True).get_data(as_text=True)
        assert "Add team member" not in html and "chip-remove" not in html and "from the sprint" not in html


def test_create_sprint_form_has_no_member_checkboxes_and_explains_why(world, login):
    html = login("manager@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert 'name="member_ids"' not in html and "Team members participating" not in html
    assert "join the sprint automatically" in html


def test_planning_sprint_with_nobody_says_how_people_join(world, login, make_sprint):
    sid = _empty_sprint(world, make_sprint, status="planning")
    html = login("manager@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert "people join automatically when a task is assigned to them" in html


def test_forged_member_ids_on_create_are_ignored(world, login):
    login("manager@demo.com").post(f"/boards/{world['board']}/sprints",
                                   data={"name": "Forged", "scrum_master_id": str(world["m1"]), "member_ids": [str(world["m2"]), str(world["m3"])]})
    sid = db.query("SELECT id FROM sprints WHERE name='Forged'", one=True)["id"]
    assert _members(sid) == {world["m1"]}


# ---- effort page still lists the automatic members, including zero-hour ones ----

def test_effort_by_member_lists_everyone_on_the_sprint(world, make_sprint, make_task):
    import stats
    sid = _empty_sprint(world, make_sprint, status="active")
    make_task("A", assignee=world["m1"], sprint_id=sid)
    make_task("B", assignee=world["m2"], sprint_id=sid)
    sprint_members.sync(sid)
    assert {r["name"] for r in stats.effort_by_member(sid)} == {"Sam Developer", "Priya Designer"}


# ---- the database upgrade for sprints that already exist ----

def _load_migration():
    path = os.path.join(db.MIGRATIONS_DIR, "0008_automatic_sprint_members.py")
    spec = importlib.util.spec_from_file_location("m0008", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_upgrade_rebuilds_planning_and_active_sprints_from_their_tasks_and_time(world, make_sprint, make_task):
    active = make_sprint(status="active", scrum_master=world["m1"])             # fixture adds m1, m2, m3 by hand
    planning = make_sprint(status="planning")
    make_task("Active work", assignee=world["m2"], sprint_id=active, stage="in_progress")
    make_task("Planned work", assignee=world["m3"], sprint_id=planning)
    tid = make_task("Old owner", assignee=None, sprint_id=active)
    db.execute("INSERT INTO time_logs (task_id,user_id,hours,sprint_id) VALUES (?,?,?,?)", (tid, world["admin"], 1, active))
    with db.connection() as conn:
        _load_migration().upgrade(conn)
    assert _members(active) == {world["m1"], world["m2"], world["admin"]}       # SM + assignee + someone who logged
    assert _members(planning) == {world["m3"]}


def test_upgrade_never_removes_people_from_a_completed_sprint(world, make_sprint, make_task):
    done = make_sprint(status="completed", scrum_master=world["m1"])
    make_task("Finished", assignee=world["m2"], sprint_id=done, stage="completed")
    with db.connection() as conn:
        _load_migration().upgrade(conn)
        _load_migration().upgrade(conn)                                          # twice is harmless
    assert _members(done) >= {world["m1"], world["m2"], world["m3"]}
