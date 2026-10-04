"""FS2101-166: filtering the board."""


def _board(client, world, **params):
    from urllib.parse import urlencode
    query = urlencode(params)
    return client.get(f"/boards/{world['board']}" + (f"?{query}" if query else "")).get_data(as_text=True)


def _tasks(world, make_task):
    make_task("Login page", assignee=world["m1"], priority="urgent", description="OAuth stuff")
    make_task("Footer links", assignee=world["m2"], priority="low")
    make_task("Fix logo", assignee=None, priority="high")


def test_filter_by_priority(world, login, make_task):
    _tasks(world, make_task)
    page = _board(login("manager@demo.com"), world, priority="urgent")
    assert "Login page" in page and "Footer links" not in page and "Fix logo" not in page


def test_filter_by_assignee_me_unassigned_and_person(world, login, make_task):
    _tasks(world, make_task)
    client = login("member1@demo.com")
    mine = _board(client, world, assignee="me")
    assert "Login page" in mine and "Footer links" not in mine
    free = _board(client, world, assignee="unassigned")
    assert "Fix logo" in free and "Login page" not in free
    theirs = _board(client, world, assignee=world["m2"])
    assert "Footer links" in theirs and "Fix logo" not in theirs


def test_text_search_matches_title_and_description_ignoring_case(world, login, make_task):
    _tasks(world, make_task)
    client = login("manager@demo.com")
    assert "Login page" in _board(client, world, q="LOGIN") and "Footer links" not in _board(client, world, q="LOGIN")
    assert "Login page" in _board(client, world, q="oauth")


def test_filters_combine_and_invalid_values_are_ignored(world, login, make_task):
    _tasks(world, make_task)
    client = login("manager@demo.com")
    page = _board(client, world, priority="urgent", assignee="unassigned")
    assert "Login page" not in page and "Fix logo" not in page
    everything = _board(client, world, priority="banana", assignee="not-a-number")
    assert all(t in everything for t in ("Login page", "Footer links", "Fix logo"))


def test_sprint_columns_are_filtered_too_and_planning_cards_show_assignees(world, login, make_sprint, make_task):
    planning = make_sprint(status="planning", name="Next")
    make_task("Planned alpha", assignee=world["m1"], sprint_id=planning, priority="low")
    make_task("Planned beta", assignee=world["m2"], sprint_id=planning, priority="high")
    client = login("manager@demo.com")
    page = _board(client, world)
    assert "Sam Developer" in page and "Priya Designer" in page            # assignee names visible in planning
    filtered = _board(client, world, assignee=world["m1"])
    assert "Planned alpha" in filtered and "Planned beta" not in filtered


def test_filter_bar_keeps_values_clear_link_and_totals(world, login, make_sprint, make_task):
    active = make_sprint(status="active")
    make_task("One", assignee=world["m1"], sprint_id=active, priority="low")
    make_task("Two", assignee=world["m2"], sprint_id=active, priority="high")
    page = _board(login("manager@demo.com"), world, priority="high", sort="recent")
    assert "Clear filters" in page and "Showing matching tasks only" in page
    assert '<option value="high" selected>' in page                         # the dropdown remembers the choice
    assert "sort=recent" in page                                            # and the Clear link keeps the sort order
