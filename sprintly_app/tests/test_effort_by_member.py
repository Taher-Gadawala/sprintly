"""FS2101-158: effort per member for a sprint and board-wide."""
import database as db
import stats


def _log(task, user, hours, sprint):
    db.execute("INSERT INTO time_logs (task_id,user_id,hours,sprint_id) VALUES (?,?,?,?)", (task, user, hours, sprint))


def _by_name(rows):
    return {r["name"]: r for r in rows}


def test_hours_are_split_per_person_and_zero_hour_members_are_listed(world, make_sprint, make_task):
    sprint = make_sprint(status="active")
    t1 = make_task("A", sprint_id=sprint); t2 = make_task("B", sprint_id=sprint)
    _log(t1, world["m1"], 3, sprint); _log(t2, world["m1"], 1, sprint); _log(t2, world["m2"], 4, sprint)
    rows = _by_name(stats.effort_by_member(sprint))
    assert rows["Sam Developer"]["hours"] == 4 and rows["Sam Developer"]["tasks"] == 2
    assert rows["Priya Designer"]["hours"] == 4
    assert rows["Leo Engineer"]["hours"] == 0                      # in the sprint, logged nothing
    assert sum(r["share"] for r in rows.values()) == 100


def test_deleted_tasks_and_other_sprints_are_excluded(world, make_sprint, make_task):
    s1 = make_sprint(status="completed", name="S1"); s2 = make_sprint(status="active", name="S2")
    keep = make_task("keep", sprint_id=s2); gone = make_task("gone", sprint_id=s2)
    _log(keep, world["m1"], 2, s2); _log(gone, world["m1"], 5, s2); _log(keep, world["m1"], 7, s1)
    db.execute("UPDATE tasks SET deleted_at=datetime('now') WHERE id=?", (gone,))
    assert _by_name(stats.effort_by_member(s2))["Sam Developer"]["hours"] == 2


def test_board_total_spans_all_sprints(world, make_sprint, make_task):
    s1 = make_sprint(status="completed", name="S1"); s2 = make_sprint(status="active", name="S2")
    task = make_task("T", sprint_id=s2)
    _log(task, world["m1"], 7, s1); _log(task, world["m1"], 2, s2); _log(task, world["m2"], 1, s2)
    board = _by_name(stats.effort_by_member_board(world["board"]))
    assert board["Sam Developer"]["hours"] == 9 and board["Priya Designer"]["hours"] == 1
    assert board["Sam Developer"]["share"] == 90


def test_sprint_page_and_json_show_both_views(world, login, make_sprint, make_task):
    sprint = make_sprint(status="active")
    task = make_task("T", sprint_id=sprint)
    _log(task, world["m1"], 2.5, sprint)
    client = login("manager@demo.com")
    page = client.get(f"/sprints/{sprint}").get_data(as_text=True)
    assert "Effort by team member" in page and "This sprint" in page and "Whole board" in page and "2.5h" in page
    data = client.get(f"/sprints/{sprint}/member_effort.json").get_json()
    assert data["sprint"][0]["name"] == "Sam Developer" and data["board"][0]["hours"] == 2.5
