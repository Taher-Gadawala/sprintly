"""FS2101-380: the Type feature (create, edit, dropdown, badge, filter, report)."""
import database as db
import reports
import task_types
from tests.conftest import sprint_row, task_row


def _create(client, world, **fields):
    data = {"title": "A task", **fields}
    return client.post(f"/boards/{world['board']}/tasks", data=data)


def _type_of(title):
    return db.query("SELECT type FROM tasks WHERE title=?", (title,), one=True)["type"]


# ---- create ----

def test_new_task_defaults_to_task_when_no_type_is_sent(world, login):
    _create(login("manager@demo.com"), world, title="Plain")
    assert _type_of("Plain") == "task"


def test_each_type_can_be_chosen_when_creating(world, login):
    client = login("manager@demo.com")
    for value in ("bug", "task", "feature", "us"):
        _create(client, world, title=f"T-{value}", type=value)
        assert _type_of(f"T-{value}") == value


def test_unknown_type_is_rejected_and_nothing_is_created(world, login):
    resp = _create(login("manager@demo.com"), world, title="Odd", type="epic")
    assert resp.status_code == 302
    assert db.query("SELECT id FROM tasks WHERE title='Odd'") == []


def test_unknown_type_shows_a_clear_message(world, login):
    client = login("manager@demo.com")
    _create(client, world, title="Odd", type="epic")
    assert "Choose a valid task type" in client.get(f"/boards/{world['board']}").get_data(as_text=True)


# ---- edit ----

def test_edit_changes_the_type(world, login, make_task):
    tid = make_task("Edit me")
    login("manager@demo.com").post(f"/tasks/{tid}/edit", data={"title": "Edit me", "type": "bug"})
    assert task_row(tid)["type"] == "bug"


def test_edit_that_does_not_send_a_type_keeps_it(world, login, make_task):
    tid = make_task("Keep", type="feature")
    login("manager@demo.com").post(f"/tasks/{tid}/edit", data={"title": "Keep renamed"})
    row = task_row(tid)
    assert row["type"] == "feature" and row["title"] == "Keep renamed"


def test_edit_with_an_unknown_type_changes_nothing(world, login, make_task):
    tid = make_task("Safe", type="us")
    login("manager@demo.com").post(f"/tasks/{tid}/edit", data={"title": "Hacked", "type": "epic"})
    row = task_row(tid)
    assert row["type"] == "us" and row["title"] == "Safe"


def test_a_person_who_may_not_edit_cannot_change_the_type(world, login, make_task):
    tid = make_task("Not yours", created_by=world["manager"], type="task")
    resp = login("member1@demo.com").post(f"/tasks/{tid}/edit", data={"title": "x", "type": "bug"})
    assert resp.status_code == 403 and task_row(tid)["type"] == "task"


# ---- dropdown, tooltip, badge ----

def test_add_task_form_has_the_dropdown_with_four_options_and_a_tooltip(world, login):
    html = login("manager@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    tag = html.split('aria-label="Task type"')[1]
    select = tag.split("</select>")[0]
    for label in ("Bug", "Task", "Feature", "Story"):
        assert f">{label}</option>" in select
    assert select.startswith(' title="Bug: Something that is broken')          # tooltip lists all four types
    assert "Story: A user story" in select


def test_edit_form_preselects_the_current_type(world, login, make_task):
    make_task("Has type", type="feature")
    html = login("manager@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert 'value="feature" title="New behaviour that users can see or use." selected' in html


def test_badge_appears_on_cards_detail_and_my_tasks(world, login, make_task, make_sprint):
    sid = make_sprint(status="active")
    make_task("Crash", assignee=world["m1"], sprint_id=sid, type="bug")
    tid = make_task("Story", assignee=world["m1"], type="us")
    member = login("member1@demo.com")
    assert "badge-type-bug" in member.get(f"/boards/{world['board']}").get_data(as_text=True)
    assert "badge-type-us" in member.get(f"/tasks/{tid}").get_data(as_text=True)
    mine = member.get("/my-tasks").get_data(as_text=True)
    assert "badge-type-bug" in mine and "badge-type-us" in mine


# ---- filter ----

def _titles_on_board(client, world, query=""):
    html = client.get(f"/boards/{world['board']}{query}").get_data(as_text=True)
    return {t for t in ("Bug one", "Feature one", "Task one", "Story one") if t in html}


def test_filter_shows_only_the_chosen_type(world, login, make_task):
    for title, kind in (("Bug one", "bug"), ("Feature one", "feature"), ("Task one", "task"), ("Story one", "us")):
        make_task(title, type=kind)
    client = login("manager@demo.com")
    assert _titles_on_board(client, world) == {"Bug one", "Feature one", "Task one", "Story one"}
    assert _titles_on_board(client, world, "?type=bug") == {"Bug one"}
    assert _titles_on_board(client, world, "?type=us") == {"Story one"}


def test_type_filter_combines_with_the_other_filters(world, login, make_task):
    make_task("Bug one", type="bug", priority="urgent")
    make_task("Feature one", type="bug", priority="low")
    client = login("manager@demo.com")
    assert _titles_on_board(client, world, "?type=bug&priority=urgent") == {"Bug one"}


def test_unknown_filter_value_is_ignored_and_the_dropdown_remembers_the_choice(world, login, make_task):
    make_task("Bug one", type="bug")
    make_task("Task one", type="task")
    client = login("manager@demo.com")
    assert _titles_on_board(client, world, "?type=banana") == {"Bug one", "Task one"}
    assert 'value="bug" selected' in client.get(f"/boards/{world['board']}?type=bug").get_data(as_text=True)


def test_filter_applies_to_the_sprint_columns_too(world, login, make_task, make_sprint):
    sid = make_sprint(status="active")
    make_task("Bug one", sprint_id=sid, type="bug", stage="in_progress")
    make_task("Task one", sprint_id=sid, type="task", stage="in_progress")
    assert _titles_on_board(login("manager@demo.com"), world, "?type=bug") == {"Bug one"}


# ---- report ----

def test_report_counts_each_type_including_zero_rows(world, make_task, make_sprint):
    sid = make_sprint(status="active")
    make_task("a", sprint_id=sid, type="bug", stage="completed")
    make_task("b", sprint_id=sid, type="bug", stage="todo")
    make_task("c", sprint_id=sid, type="feature", stage="completed")
    rows = {r["type"]: r for r in reports.sprint_report(sprint_row(sid))["by_type"]}
    assert (rows["bug"]["total"], rows["bug"]["completed"]) == (2, 1)
    assert (rows["feature"]["total"], rows["feature"]["completed"]) == (1, 1)
    assert (rows["task"]["total"], rows["us"]["total"]) == (0, 0)


def test_report_still_counts_unfinished_tasks_that_were_carried_over(world, login, make_task, make_sprint):
    sid = make_sprint(status="active", scrum_master=world["m1"])
    make_task("done", sprint_id=sid, type="us", stage="completed")
    make_task("left", sprint_id=sid, type="bug", stage="in_progress")
    login("manager@demo.com").post(f"/sprints/{sid}/complete", data={"carry": "backlog"})
    rows = {r["type"]: r for r in reports.sprint_report(sprint_row(sid))["by_type"]}
    assert (rows["us"]["total"], rows["us"]["completed"]) == (1, 1)
    assert (rows["bug"]["total"], rows["bug"]["completed"]) == (1, 0)


def test_report_page_shows_the_type_table(world, login, make_task, make_sprint):
    sid = make_sprint(status="active")
    make_task("a", sprint_id=sid, type="feature", stage="completed")
    html = login("manager@demo.com").get(f"/sprints/{sid}/report").get_data(as_text=True)
    assert "Tasks by type" in html and "badge-type-feature" in html


def test_user_story_type_is_labelled_story_like_jira(world, login, make_task):
    # FS2101-376: the label people see is "Story"; the stored value stays "us" so no migration is needed.
    assert task_types.LABELS["us"] == "Story"
    tid = make_task("Login story", type="us")
    html = login("manager@demo.com").get(f"/tasks/{tid}").get_data(as_text=True)
    assert ">Story</span>" in html and ">US</span>" not in html
