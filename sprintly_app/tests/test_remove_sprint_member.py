"""FS2101-269: managers can remove a member from a sprint that is still in planning."""
import database as db
from tests.conftest import sprint_row


def _members(sprint):
    return {r["user_id"] for r in db.query("SELECT user_id FROM sprint_members WHERE sprint_id=?", (sprint,))}


def _planning(make_sprint, world, sm="m1"):
    return make_sprint(status="planning", scrum_master=world[sm])          # conftest adds m1, m2, m3 as members


def test_manager_can_remove_a_member_with_no_tasks_and_it_is_logged(world, login, make_sprint):
    sprint = _planning(make_sprint, world)
    resp = login("manager@demo.com").post(f"/sprints/{sprint}/members/{world['m3']}/remove")
    assert resp.status_code == 302
    assert world["m3"] not in _members(sprint) and {world["m1"], world["m2"]} <= _members(sprint)
    actions = [r["action"] for r in db.query("SELECT action FROM history_log WHERE entity_type='sprint' AND entity_id=?", (sprint,))]
    assert "removed Leo Engineer from the sprint" in actions


def test_admin_can_also_remove(world, login, make_sprint):
    sprint = _planning(make_sprint, world)
    login("admin@demo.com").post(f"/sprints/{sprint}/members/{world['m3']}/remove")
    assert world["m3"] not in _members(sprint)


def test_scrum_master_cannot_be_removed_until_replaced(world, login, make_sprint):
    sprint = _planning(make_sprint, world, sm="m1")
    client = login("manager@demo.com")
    page = client.post(f"/sprints/{sprint}/members/{world['m1']}/remove", follow_redirects=True).get_data(as_text=True)
    assert world["m1"] in _members(sprint) and "is the Scrum Master" in page
    client.post(f"/sprints/{sprint}/edit", data={"name": "S", "scrum_master_id": str(world["m2"])})
    client.post(f"/sprints/{sprint}/members/{world['m1']}/remove")
    assert world["m1"] not in _members(sprint)


def test_someone_with_tasks_in_the_sprint_cannot_be_removed_until_reassigned(world, login, make_sprint, make_task):
    sprint = _planning(make_sprint, world)
    task = make_task("Their task", assignee=world["m3"], sprint_id=sprint)
    client = login("manager@demo.com")
    page = client.post(f"/sprints/{sprint}/members/{world['m3']}/remove", follow_redirects=True).get_data(as_text=True)
    assert world["m3"] in _members(sprint) and "Reassign them first" in page and "1 task(s)" in page
    db.execute("UPDATE tasks SET assignee_id=? WHERE id=?", (world["m2"], task))
    client.post(f"/sprints/{sprint}/members/{world['m3']}/remove")
    assert world["m3"] not in _members(sprint)


def test_deleted_tasks_do_not_block_removal(world, login, make_sprint, make_task):
    sprint = _planning(make_sprint, world)
    task = make_task("Gone", assignee=world["m3"], sprint_id=sprint)
    db.execute("UPDATE tasks SET deleted_at=datetime('now') WHERE id=?", (task,))
    login("manager@demo.com").post(f"/sprints/{sprint}/members/{world['m3']}/remove")
    assert world["m3"] not in _members(sprint)


def test_only_managers_of_the_group_can_remove(world, login, make_sprint):
    sprint = _planning(make_sprint, world)
    for who in ("member1@demo.com", "member2@demo.com", "manager2@demo.com"):
        assert login(who).post(f"/sprints/{sprint}/members/{world['m3']}/remove").status_code == 403
    assert world["m3"] in _members(sprint)


def test_cannot_remove_once_the_sprint_has_started_or_finished(world, login, make_sprint):
    for status in ("active", "completed"):
        sprint = make_sprint(status=status, scrum_master=world["m1"], name=f"S-{status}")
        login("manager@demo.com").post(f"/sprints/{sprint}/members/{world['m3']}/remove")
        assert world["m3"] in _members(sprint), status


def test_removing_someone_who_is_not_on_the_sprint_is_a_404(world, login, make_sprint):
    sprint = _planning(make_sprint, world)
    db.execute("DELETE FROM sprint_members WHERE sprint_id=? AND user_id=?", (sprint, world["m3"]))
    assert login("manager@demo.com").post(f"/sprints/{sprint}/members/{world['m3']}/remove").status_code == 404


def test_remove_buttons_show_only_to_managers(world, login, make_sprint):
    _planning(make_sprint, world)
    url = f"/boards/{world['board']}"
    manager_page = login("manager@demo.com").get(url).get_data(as_text=True)
    assert "Remove Leo Engineer from the sprint" in manager_page and "Remove Leo Engineer from this sprint?" in manager_page
    assert "chip-remove" not in login("member2@demo.com").get(url).get_data(as_text=True)
