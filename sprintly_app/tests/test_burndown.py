"""FS2101-156: the burndown is based on remaining work, not on raw logged hours."""
import database as db
import stats


def _sprint(world):
    return db.execute(
        """INSERT INTO sprints (board_id,name,status,start_date,started_at,end_date,completed_at)
           VALUES (?,?,?,?,?,?,?)""",
        (world["board"], "S", "completed", "2026-10-01", "2026-10-01 00:00:00", "2026-10-05", "2026-10-04 12:00:00"))


def _task(make_task, sprint, title, hours):
    return make_task(title, sprint_id=sprint, expected_hours=hours)


def _log(task, sprint, hours, ts):
    db.execute("INSERT INTO time_logs (task_id,user_id,hours,sprint_id,created_at) VALUES (?,?,?,?,?)", (task, 1, hours, sprint, ts))


def _complete(task, ts):
    db.execute("UPDATE tasks SET stage='completed', completed_at=? WHERE id=?", (ts, task))


def _series(sprint):
    return stats.burndown_series(db.query("SELECT * FROM sprints WHERE id=?", (sprint,), one=True))


def _ys(series):
    return [p["y"] for p in series["actual"]]


def test_starts_at_planned_hours_and_ideal_matches(world, make_task):
    sprint = _sprint(world)
    _task(make_task, sprint, "A", 4); _task(make_task, sprint, "B", 6)
    series = _series(sprint)
    assert series["planned_hours"] == 10
    assert series["ideal"][0] == {"x": 0, "y": 10}
    assert series["actual"][0] == {"x": 0, "y": 10}


def test_completing_a_task_drops_the_chart_even_with_no_hours_logged(world, make_task):
    sprint = _sprint(world)
    a = _task(make_task, sprint, "A", 4); _task(make_task, sprint, "B", 6)
    _complete(a, "2026-10-02 03:00:00")
    assert _ys(_series(sprint))[:2] == [10, 6]


def test_logging_hours_burns_down_that_task_only(world, make_task):
    sprint = _sprint(world)
    a = _task(make_task, sprint, "A", 4); _task(make_task, sprint, "B", 6)
    _log(a, sprint, 3, "2026-10-02 01:00:00")
    assert _ys(_series(sprint))[:2] == [10, 7]


def test_overrunning_one_task_does_not_burn_down_others(world, make_task):
    sprint = _sprint(world)
    a = _task(make_task, sprint, "A", 2); _task(make_task, sprint, "B", 8)
    _log(a, sprint, 9, "2026-10-02 01:00:00")                  # 7h over its estimate
    assert _ys(_series(sprint))[:2] == [10, 8]                  # B's 8h are still remaining


def test_full_story_from_the_acceptance_criteria(world, make_task):
    sprint = _sprint(world)
    a = _task(make_task, sprint, "A", 4); b = _task(make_task, sprint, "B", 6); _task(make_task, sprint, "C", 2)
    _log(a, sprint, 3, "2026-10-02 01:00:00")                   # 12 -> 9
    _complete(a, "2026-10-02 03:00:00")                         # A done -> 8
    _log(b, sprint, 10, "2026-10-03 01:00:00")                  # B overruns -> 2 (only C left)
    assert _ys(_series(sprint))[:4] == [12, 9, 8, 2]


def test_reopening_a_task_restores_its_remaining_work(world, make_task):
    sprint = _sprint(world)
    a = _task(make_task, sprint, "A", 4); _task(make_task, sprint, "B", 6)
    _log(a, sprint, 3, "2026-10-02 01:00:00")
    _complete(a, "2026-10-02 03:00:00")
    db.execute("UPDATE tasks SET stage='in_progress', completed_at=NULL WHERE id=?", (a,))
    assert _series(sprint)["actual"][-1]["y"] == 7              # A has 1h left again + B 6h


def test_deleted_tasks_are_ignored(world, make_task):
    sprint = _sprint(world)
    _task(make_task, sprint, "A", 4); gone = _task(make_task, sprint, "B", 6)
    db.execute("UPDATE tasks SET deleted_at=datetime('now') WHERE id=?", (gone,))
    assert _series(sprint)["planned_hours"] == 4


def test_carried_over_tasks_still_count_for_the_sprint_they_left(world, make_task):
    sprint = _sprint(world)
    _task(make_task, sprint, "A", 4)
    carried = make_task("B", sprint_id=None, expected_hours=6)       # went back to the backlog on completion
    db.execute("INSERT INTO sprint_carryover (task_id, from_sprint_id) VALUES (?,?)", (carried, sprint))
    assert _series(sprint)["planned_hours"] == 10


def test_actual_line_never_goes_below_zero_and_reaches_the_cutoff(world, make_task):
    sprint = _sprint(world)
    a = _task(make_task, sprint, "A", 2)
    _log(a, sprint, 5, "2026-10-02 01:00:00")
    series = _series(sprint)
    assert min(_ys(series)) == 0
    assert series["actual"][-1]["x"] == 84.0                    # 2026-10-04 12:00 is 84h after the start
