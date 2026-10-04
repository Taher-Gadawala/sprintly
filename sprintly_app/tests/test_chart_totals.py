"""FS2101-157: chart times are timezone-correct and totals ignore deleted tasks."""
import database as db
import stats
import timeutil
from tests.conftest import task_row


def _sprint(world, started_at, completed_at="2026-10-04 12:00:00", end_date="2026-10-05"):
    return db.execute(
        """INSERT INTO sprints (board_id,name,status,start_date,started_at,end_date,completed_at)
           VALUES (?,?,?,?,?,?,?)""",
        (world["board"], "S", "completed", "2026-10-01", started_at, end_date, completed_at))


def _log(task, sprint, hours, ts):
    db.execute("INSERT INTO time_logs (task_id,user_id,hours,sprint_id,created_at) VALUES (?,?,?,?,?)",
               (task, 1, hours, sprint, ts))


def test_window_is_utc_aware_and_end_is_end_of_kl_day(world):
    sid = _sprint(world, "2026-10-01 00:30:00")
    start, end, cutoff = stats._sprint_window(db.query("SELECT * FROM sprints WHERE id=?", (sid,), one=True))
    assert start.tzinfo is not None and end.tzinfo is not None
    assert end.isoformat().startswith("2026-10-05T15:59:59")      # 23:59:59 KL (UTC+8) = 15:59:59 UTC
    assert cutoff.isoformat().startswith("2026-10-04T12:00:00")


def test_old_sprint_without_started_at_starts_at_kl_midnight(world):
    sid = _sprint(world, None)
    start, _, _ = stats._sprint_window(db.query("SELECT * FROM sprints WHERE id=?", (sid,), one=True))
    assert start.isoformat().startswith("2026-09-30T16:00:00")    # 00:00 KL = 16:00 UTC the day before


def test_log_made_early_morning_kl_is_not_before_sprint_start(world, make_task):
    sid = _sprint(world, None)                                    # starts 2026-09-30 16:00 UTC
    task = make_task("T", sprint_id=sid)
    _log(task, sid, 1, "2026-09-30 17:00:00")                    # 01:00 KL on Oct 1
    points = stats.effort_series(db.query("SELECT * FROM sprints WHERE id=?", (sid,), one=True))["cumulative"]
    assert points[1] == {"x": 1.0, "y": 1.0}


def test_deleted_tasks_do_not_count(world, make_task):
    sid = _sprint(world, "2026-10-01 00:00:00")
    keep = make_task("keep", sprint_id=sid, expected_hours=4)
    gone = make_task("gone", sprint_id=sid, expected_hours=6)
    _log(keep, sid, 2, "2026-10-02 01:00:00")
    _log(gone, sid, 5, "2026-10-02 02:00:00")
    db.execute("UPDATE tasks SET deleted_at=datetime('now') WHERE id=?", (gone,))
    assert stats.sprint_logged_hours(sid) == 2
    assert stats.sprint_planned_hours(sid) == 4
    sprint = db.query("SELECT * FROM sprints WHERE id=?", (sid,), one=True)
    assert stats.effort_series(sprint)["cumulative"][-1]["y"] == 2


def test_hours_logged_in_other_sprints_do_not_count(world, make_task):
    a = _sprint(world, "2026-10-01 00:00:00")
    b = _sprint(world, "2026-10-06 00:00:00", completed_at="2026-10-09 12:00:00", end_date="2026-10-10")
    task = make_task("carried", sprint_id=b)
    _log(task, a, 3, "2026-10-02 01:00:00")                      # logged back in sprint A
    _log(task, b, 1, "2026-10-07 01:00:00")
    assert stats.sprint_logged_hours(a) == 3
    assert stats.sprint_logged_hours(b) == 1


def test_page_header_total_matches_effort_chart(world, login, make_task):
    sid = _sprint(world, "2026-10-01 00:00:00")
    task = make_task("T", sprint_id=sid, expected_hours=8)
    _log(task, sid, 2, "2026-10-02 01:00:00")
    _log(task, sid, 1.5, "2026-10-03 01:00:00")
    client = login("manager@demo.com")
    chart = client.get(f"/sprints/{sid}/effort.json").get_json()
    assert chart["cumulative"][-1]["y"] == stats.sprint_logged_hours(sid) == 3.5
    page = client.get(f"/sprints/{sid}").get_data(as_text=True)
    assert "3.5" in page
