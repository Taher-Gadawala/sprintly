"""
Chart data for the active sprint view.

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


def _sprint_window(sprint):
    """(start_dt, end_dt, now). end_dt is the END of the target/completion
    day, so a log made any time on that day still counts toward it."""
    start_dt = datetime.datetime.combine(datetime.date.fromisoformat(sprint["start_date"]), datetime.time.min)
    end_date_str = sprint["end_date"] or sprint["start_date"]
    end_dt = datetime.datetime.combine(datetime.date.fromisoformat(end_date_str), datetime.time.max)
    return start_dt, end_dt, datetime.datetime.now()


def _sprint_logs(sprint_id):
    return db.query(
        """SELECT created_at, hours FROM time_logs
           WHERE task_id IN (SELECT id FROM tasks WHERE sprint_id=?)
           ORDER BY created_at""",
        (sprint_id,),
    )


def burndown_series(sprint):
    if not sprint["start_date"]:
        return {"start_iso": None, "planned_hours": 0, "ideal": [], "actual": [], "forecast": []}

    start_dt, end_dt, now = _sprint_window(sprint)
    display_end_dt = max(end_dt, now) if sprint["status"] == "active" else end_dt
    cutoff = end_dt if sprint["status"] == "completed" else now
    total_hours = max((end_dt - start_dt).total_seconds() / 3600.0, 1.0)
    planned = sprint["planned_hours"] or 0

    def hrs(dt):
        return round((dt - start_dt).total_seconds() / 3600.0, 3)

    # Ideal: a straight line only needs its two endpoints -- down to zero
    # at the target end, then flat if the sprint has run past that date.
    ideal = [{"x": 0, "y": planned}, {"x": hrs(end_dt), "y": 0}]
    if display_end_dt > end_dt:
        ideal.append({"x": hrs(display_end_dt), "y": 0})

    # Real, logged data points only -- this is what the forecast regresses
    # on. Kept separate from the rendered "actual" line below because that
    # line gets an extra synthetic point (see below) that isn't evidence
    # of anything and would otherwise quietly bias the regression toward
    # "zero velocity" every time nothing has been logged yet.
    evidence = [{"x": 0, "y": planned}]
    cumulative = 0.0
    for row in _sprint_logs(sprint["id"]):
        ts = datetime.datetime.fromisoformat(row["created_at"])
        if ts > cutoff:
            continue
        cumulative += row["hours"]
        evidence.append({"x": hrs(ts), "y": round(max(planned - cumulative, 0), 2)})

    # For rendering, extend the actual line flat to "now" (or completion)
    # so it visibly reaches the present moment even before anything's
    # logged, rather than stopping dead at the anchor point.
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

    start_dt, end_dt, now = _sprint_window(sprint)
    cutoff = end_dt if sprint["status"] == "completed" else now

    def hrs(dt):
        return round((dt - start_dt).total_seconds() / 3600.0, 3)

    cumulative_list = [{"x": 0, "y": 0}]
    cumulative = 0.0
    for row in _sprint_logs(sprint["id"]):
        ts = datetime.datetime.fromisoformat(row["created_at"])
        if ts > cutoff:
            continue
        cumulative += row["hours"]
        cumulative_list.append({"x": hrs(ts), "y": round(cumulative, 2)})
    cutoff_x = hrs(cutoff)
    if cutoff_x > cumulative_list[-1]["x"]:
        cumulative_list.append({"x": cutoff_x, "y": cumulative_list[-1]["y"]})

    return {"start_iso": start_dt.isoformat(), "cumulative": cumulative_list}
