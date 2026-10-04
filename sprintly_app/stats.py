"""
Chart data for the active sprint view.

TIME RULE (FS2101-157): everything here is computed with UTC-aware datetimes.
Timestamps in the database are UTC; the sprint's target end is a Kuala Lumpur
calendar date, so "end of that day" is converted to UTC with timeutil. The old
code compared UTC timestamps with the server's local clock, which shifted
every point by the timezone offset.

The burndown, effort, and forecast lines all plot against a single
"hours since sprint start" numeric axis, using each time log's real
created_at timestamp, rather than one point per calendar day. This
matters more than it looks: a day-granularity chart is flat and
uninformative -- and the forecast is mathematically indistinguishable
from the ideal line -- until multiple calendar days have actually
passed with logged work. Plotting by timestamp means logging time this
afternoon shows up as a real, distinct point on the chart this
afternoon, not "sometime after tomorrow."

burndown_series(): "ideal" is the straight-line pace from the sprint's
planned hours down to zero at the target end date. "actual" plots
remaining hours (planned minus cumulative logged) at the moment of each
log entry, anchored at the sprint's start and extended flat up to the
current moment (or the sprint's completion) so the line always visibly
reaches "now" even before anything's been logged. "forecast" is a
least-squares trend line through the actual points, projected forward to
the end of the display window -- with only one distinct data point (i.e.
nothing logged yet) there's no evidence of a different pace, so it
mirrors the ideal line, which is the only honest guess at that point.

effort_series(): cumulative hours logged, plotted the same way.
"""
import datetime
import database as db
import timeutil


def _sprint_window(sprint):
    """(start, end, cutoff) as UTC-aware datetimes.
    start  - when the sprint really started (started_at, or KL midnight of start_date for old rows)
    end    - the END of the target day in Kuala Lumpur, so logs on that day still count
    cutoff - where the actual line stops: now, or the completion time of a finished sprint"""
    if sprint["started_at"]:
        start = timeutil.parse_db_utc(sprint["started_at"])
    else:
        start = timeutil.kl_day_start_utc(sprint["start_date"])
    end = timeutil.kl_day_end_utc(sprint["end_date"] or sprint["start_date"])
    if end <= start:                                # e.g. ended the day it started
        end = start + datetime.timedelta(hours=1)
    if sprint["status"] == "completed":
        cutoff = timeutil.parse_db_utc(sprint["completed_at"]) if sprint["completed_at"] else end
    else:
        cutoff = timeutil.now_utc()
    return start, end, cutoff


def _sprint_logs(sprint_id):
    """Time entries logged IN this sprint, ignoring tasks that were deleted."""
    rows = db.query(
        """SELECT l.created_at, l.hours, l.user_id, l.task_id FROM time_logs l
           JOIN tasks t ON t.id = l.task_id
           WHERE l.sprint_id = ? AND t.deleted_at IS NULL
           ORDER BY l.created_at""",
        (sprint_id,),
    )
    return [
        {"ts": timeutil.parse_db_utc(r["created_at"]), "hours": r["hours"], "user_id": r["user_id"], "task_id": r["task_id"]}
        for r in rows
    ]


def sprint_logged_hours(sprint_id):
    """Total hours logged in the sprint. The page header AND the charts use this
    same definition, so they can no longer disagree."""
    return round(sum(l["hours"] for l in _sprint_logs(sprint_id)), 2)


def _sprint_tasks(sprint_id):
    """Tasks that belong to the sprint: the ones in it now, plus the ones that
    were carried out of it when it completed (FS2101-162). Deleted tasks never count."""
    return db.query(
        """SELECT id, expected_hours, completed_at FROM tasks
           WHERE deleted_at IS NULL
             AND (sprint_id = ? OR id IN (SELECT task_id FROM sprint_carryover WHERE from_sprint_id = ?))""",
        (sprint_id, sprint_id),
    )


def sprint_planned_hours(sprint_id):
    """Sum of the estimates of the sprint's tasks (see _sprint_tasks)."""
    return round(sum(t["expected_hours"] or 0 for t in _sprint_tasks(sprint_id)), 2)


def _remaining_timeline(sprint_id, cutoff):
    """[(timestamp, total hours remaining)] after every event that changes the remaining work.

    Remaining work of ONE task:
        0                                  once the task is completed
        max(estimate - hours logged, 0)    otherwise   (never negative)
    Sprint remaining = the sum over all tasks. So
      * completing a task drops the chart even if nobody logged time on it, and
      * a task that overruns its estimate cannot make OTHER tasks look finished.
    Reopening a task (completed_at back to NULL) puts its remaining work back.
    """
    tasks = {t["id"]: t for t in _sprint_tasks(sprint_id)}
    events = []                                           # (time, order, task_id, hours)
    for t in tasks.values():
        if t["completed_at"]:
            done_at = timeutil.parse_db_utc(t["completed_at"])
            if done_at <= cutoff:
                events.append((done_at, 0, t["id"], 0))
    for log in _sprint_logs(sprint_id):
        if log["ts"] <= cutoff and log["task_id"] in tasks:
            events.append((log["ts"], 1, log["task_id"], log["hours"]))
    events.sort(key=lambda e: (e[0], e[1]))

    logged = {tid: 0.0 for tid in tasks}
    finished = set()
    timeline = []
    for when, kind, task_id, hours in events:
        if kind == 0:
            finished.add(task_id)
        else:
            logged[task_id] += hours
        remaining = sum(
            0 if tid in finished else max((t["expected_hours"] or 0) - logged[tid], 0)
            for tid, t in tasks.items()
        )
        timeline.append((when, round(remaining, 2)))
    return timeline


def burndown_series(sprint):
    if not sprint["start_date"]:
        return {"start_iso": None, "planned_hours": 0, "ideal": [], "actual": [], "forecast": []}

    start_dt, end_dt, cutoff = _sprint_window(sprint)
    now = timeutil.now_utc()
    display_end_dt = max(end_dt, now) if sprint["status"] == "active" else end_dt
    total_hours = max((end_dt - start_dt).total_seconds() / 3600.0, 1.0)
    planned = sprint_planned_hours(sprint["id"])

    def hrs(dt):
        return round(max((dt - start_dt).total_seconds() / 3600.0, 0), 3)

    # Ideal: a straight line only needs its two endpoints -- down to zero
    # at the target end, then flat if the sprint has run past that date.
    ideal = [{"x": 0, "y": planned}, {"x": hrs(end_dt), "y": 0}]
    if display_end_dt > end_dt:
        ideal.append({"x": hrs(display_end_dt), "y": 0})

    # Real data points only (this is what the forecast regresses on): the plan
    # at the start, then the remaining work after every log / completion.
    evidence = [{"x": 0, "y": planned}]
    for when, remaining in _remaining_timeline(sprint["id"], cutoff):
        evidence.append({"x": hrs(when), "y": remaining})

    # For rendering, extend the actual line flat to "now" (or completion)
    actual = list(evidence)
    cutoff_x = hrs(cutoff)
    if cutoff_x > actual[-1]["x"]:
        actual.append({"x": cutoff_x, "y": actual[-1]["y"]})

    forecast = _predict(evidence, planned, total_hours, cutoff_x, actual[-1]["y"], hrs(display_end_dt))
    return {
        "start_iso": start_dt.isoformat(),
        "planned_hours": planned,
        "ideal": ideal,
        "actual": actual,
        "forecast": forecast,
    }


def _predict(evidence, planned, total_hours, cutoff_x, current_y, display_end_x):
    """Estimates a velocity (hours burned per hour elapsed) by least-squares
    fit through the real logged data points, then projects forward from
    wherever the actual line currently stands -- so the forecast always
    connects smoothly to the actual line instead of jumping to wherever
    the raw regression formula would put it.

    With no real evidence yet (nothing logged), there's no basis to expect
    anything other than the plan, so the forecast is drawn as a direct
    continuation of the ideal line itself, rather than "flat, then
    catching up" -- that would make it look like the sprint has already
    fallen behind on day one, which isn't a claim the data supports."""
    xs = [p["x"] for p in evidence]
    ys = [p["y"] for p in evidence]
    n = len(xs)
    mean_x = sum(xs) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    end_x = max(display_end_x, cutoff_x)

    if denom < 1e-6:
        ideal_slope = -planned / total_hours if total_hours else 0
        start_y = max(planned + ideal_slope * cutoff_x, 0)
        end_y = max(planned + ideal_slope * end_x, 0)
        return [{"x": cutoff_x, "y": round(start_y, 2)}, {"x": end_x, "y": round(end_y, 2)}]

    mean_y = sum(ys) / n
    slope = sum((xs[i] - mean_x) * (ys[i] - mean_y) for i in range(n)) / denom
    projected_y = max(current_y + slope * (end_x - cutoff_x), 0)
    return [
        {"x": cutoff_x, "y": round(current_y, 2)},
        {"x": end_x, "y": round(projected_y, 2)},
    ]


def effort_series(sprint):
    if not sprint["start_date"]:
        return {"start_iso": None, "cumulative": []}

    start_dt, end_dt, cutoff = _sprint_window(sprint)

    def hrs(dt):
        return round(max((dt - start_dt).total_seconds() / 3600.0, 0), 3)

    cumulative_list = [{"x": 0, "y": 0}]
    cumulative = 0.0
    for log in _sprint_logs(sprint["id"]):
        if log["ts"] > cutoff:
            continue
        cumulative += log["hours"]
        cumulative_list.append({"x": hrs(log["ts"]), "y": round(cumulative, 2)})
    cutoff_x = hrs(cutoff)
    if cutoff_x > cumulative_list[-1]["x"]:
        cumulative_list.append({"x": cutoff_x, "y": cumulative_list[-1]["y"]})

    return {"start_iso": start_dt.isoformat(), "cumulative": cumulative_list}


def _with_shares(rows):
    """rows: [{'user_id','name','hours','tasks'}] -> sorted, each with its percentage of the total."""
    total = sum(r["hours"] for r in rows)
    for r in rows:
        r["hours"] = round(r["hours"], 2)
        r["share"] = round(100 * r["hours"] / total) if total else 0
    return sorted(rows, key=lambda r: (-r["hours"], r["name"] or ""))


def effort_by_member(sprint_id):
    """Hours each person logged IN this sprint. Everyone in the sprint is listed,
    including people with 0 hours, because 'who has not logged anything' is
    exactly what a Scrum Master wants to see."""
    people = {
        r["id"]: {"user_id": r["id"], "name": r["name"], "hours": 0.0, "tasks": set()}
        for r in db.query(
            "SELECT u.id, u.name FROM users u JOIN sprint_members sm ON sm.user_id = u.id WHERE sm.sprint_id = ?",
            (sprint_id,),
        )
    }
    logs = db.query(
        """SELECT l.user_id, u.name, l.hours, l.task_id FROM time_logs l
           JOIN tasks t ON t.id = l.task_id LEFT JOIN users u ON u.id = l.user_id
           WHERE l.sprint_id = ? AND t.deleted_at IS NULL""",
        (sprint_id,),
    )
    for l in logs:
        person = people.setdefault(l["user_id"], {"user_id": l["user_id"], "name": l["name"], "hours": 0.0, "tasks": set()})
        person["hours"] += l["hours"]
        person["tasks"].add(l["task_id"])
    return _with_shares([{**p, "tasks": len(p["tasks"])} for p in people.values()])


def effort_by_member_board(board_id):
    """Board-wide total: everything each person has logged across ALL sprints of the board."""
    rows = db.query(
        """SELECT l.user_id, u.name, SUM(l.hours) AS hours, COUNT(DISTINCT l.task_id) AS tasks
           FROM time_logs l JOIN tasks t ON t.id = l.task_id LEFT JOIN users u ON u.id = l.user_id
           WHERE t.board_id = ? AND t.deleted_at IS NULL GROUP BY l.user_id""",
        (board_id,),
    )
    return _with_shares([dict(r) for r in rows])
