"""FS2101-343: a board with several ACTIVE sprints shows tabs and the selected sprint's tasks."""
from tests.conftest import future


def _two_active(world, make_sprint, make_task):
    first = make_sprint(status="active", name="Sprint Alpha")
    second = make_sprint(status="active", name="Sprint Beta")        # created later = newest
    make_task("Alpha work", assignee=world["m1"], sprint_id=first, stage="in_progress")
    make_task("Beta work", assignee=world["m2"], sprint_id=second, stage="in_progress")
    return first, second


def _board(client, world, query=""):
    return client.get(f"/boards/{world['board']}{query}").get_data(as_text=True)


def test_newest_active_sprint_is_shown_by_default(world, login, make_sprint, make_task):
    _two_active(world, make_sprint, make_task)
    html = _board(login("manager@demo.com"), world)
    assert "Beta work" in html and "Alpha work" not in html


def test_both_sprints_get_a_tab_and_the_current_one_is_marked(world, login, make_sprint, make_task):
    first, second = _two_active(world, make_sprint, make_task)
    html = _board(login("manager@demo.com"), world)
    assert 'aria-label="Active sprints on this board"' in html
    assert f"sprint={first}" in html and f"sprint={second}" in html
    assert 'class="sprint-tab active"' in html and html.count('aria-current="page"') == 1


def test_choosing_a_tab_shows_that_sprints_tasks(world, login, make_sprint, make_task):
    first, second = _two_active(world, make_sprint, make_task)
    html = _board(login("manager@demo.com"), world, f"?sprint={first}")
    assert "Alpha work" in html and "Beta work" not in html
    assert "Sprint Alpha" in html


def test_invalid_sprint_numbers_fall_back_to_the_default(world, login, make_sprint, make_task):
    _two_active(world, make_sprint, make_task)
    client = login("manager@demo.com")
    for bad in ("abc", "9999", "-1", "1;DROP", ""):
        resp = client.get(f"/boards/{world['board']}?sprint={bad}")
        assert resp.status_code == 200 and "Beta work" in resp.get_data(as_text=True), bad


def test_a_sprint_from_another_board_or_a_finished_sprint_is_not_selectable(world, login, make_sprint, make_task):
    import database as db
    _, second = _two_active(world, make_sprint, make_task)
    done = make_sprint(status="completed", name="Old")
    make_task("Old work", sprint_id=done, stage="completed")
    other_board = db.execute("INSERT INTO boards (group_id,name,tag,created_by) VALUES (?,?,?,?)",
                             (world["g1"], "Other", "OTH-1", world["manager"]))
    foreign = db.execute("INSERT INTO sprints (board_id,name,status,end_date) VALUES (?,?,?,?)",
                         (other_board, "Foreign", "active", future(5)))
    client = login("manager@demo.com")
    for sid in (done, foreign):
        html = _board(client, world, f"?sprint={sid}")
        assert "Beta work" in html and "Old work" not in html and "Foreign" not in html


def test_single_active_sprint_has_no_tabs(world, login, make_sprint, make_task):
    sid = make_sprint(status="active")
    make_task("Solo", sprint_id=sid, stage="todo")
    html = _board(login("manager@demo.com"), world)
    assert "Solo" in html and "sprint-tabs" not in html and 'name="sprint"' not in html


def test_filters_sort_and_chart_link_follow_the_selected_sprint(world, login, make_sprint, make_task):
    first, second = _two_active(world, make_sprint, make_task)
    html = _board(login("manager@demo.com"), world, f"?sprint={first}&priority=medium")
    assert f'<input type="hidden" name="sprint" value="{first}">' in html          # the filter form keeps the sprint
    assert f"sort=recent&amp;sprint={first}" in html or f"sprint={first}&amp;" in html
    assert f"/sprints/{first}" in html                                               # burndown link is for this sprint
    assert f"/sprints/{second}" not in html.split("sprint-summary-bar")[1]


def test_filter_applies_inside_the_selected_sprint(world, login, make_sprint, make_task):
    first, _ = _two_active(world, make_sprint, make_task)
    make_task("Alpha urgent", sprint_id=first, stage="todo", priority="urgent")
    html = _board(login("manager@demo.com"), world, f"?sprint={first}&priority=urgent")
    assert "Alpha urgent" in html and "Alpha work" not in html


def test_moving_a_task_returns_to_the_selected_sprint_tab(world, login, make_sprint, make_task):
    first, _ = _two_active(world, make_sprint, make_task)
    tid = make_task("Alpha move", assignee=world["m1"], sprint_id=first, stage="todo")
    resp = login("member1@demo.com").post(f"/tasks/{tid}/move", data={"to": "in_progress"},
                                          headers={"Referer": f"http://localhost/boards/{world['board']}?sprint={first}"})
    assert resp.status_code == 302 and f"sprint={first}" in resp.headers["Location"]


def test_time_logging_buttons_use_the_selected_sprints_entries(world, login, make_sprint, make_task):
    import database as db
    first, second = _two_active(world, make_sprint, make_task)
    tid = db.query("SELECT id FROM tasks WHERE title='Alpha work'", one=True)["id"]
    login("member1@demo.com").post(f"/tasks/{tid}/log_time", data={"hours": "1.5"})
    html = _board(login("member1@demo.com"), world, f"?sprint={first}")
    assert "Your entries on this task" in html
