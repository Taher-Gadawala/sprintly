"""
Chart data for the active sprint view.

burndown_series(): ideal line (straight line from planned hours to 0) vs
actual remaining hours (planned hours minus cumulative logged hours),
plus a short least-squares trend line projected from the actual data --
this is the "AI prediction" from the backlog. It's plain statistics, not
a trained model, which is worth knowing plainly rather than overselling it.

effort_series(): cumulative hours logged per day.
"""
import datetime
import database as db


def _daterange(start, end):
    d = start
    while d <= end:
        yield d
        d += datetime.timedelta(days=1)


def burndown_series(sprint):
    if not sprint["start_date"]:
        return {"labels": [], "ideal": [], "actual": [], "prediction": [], "planned_hours": 0}

    start = datetime.date.fromisoformat(sprint["start_date"])
    end = datetime.date.fromisoformat(sprint["end_date"]) if sprint["end_date"] else start
    today = datetime.date.today()
    display_end = max(end, today) if sprint["status"] == "active" else end
    total_days = (end - start).days or 1
    planned = sprint["planned_hours"] or 0

    logs = db.query(
        """SELECT log_date, SUM(hours) as h FROM time_logs
           WHERE task_id IN (SELECT id FROM tasks WHERE sprint_id=?)
           GROUP BY log_date""",
        (sprint["id"],),
    )
    logged_by_day = {row["log_date"]: row["h"] for row in logs}

    labels, ideal, actual = [], [], []
    cumulative = 0.0
    last_actual_index = None
    for i, day in enumerate(_daterange(start, display_end)):
        labels.append(day.isoformat())
        day_frac = min(i, total_days) / total_days
        ideal.append(round(planned * (1 - day_frac), 2))
        if day <= min(today, end) or sprint["status"] == "completed":
            cumulative += logged_by_day.get(day.isoformat(), 0)
            actual.append(round(max(planned - cumulative, 0), 2))
            last_actual_index = i
        else:
            actual.append(None)

    prediction = _predict(actual, labels, last_actual_index)
    return {"labels": labels, "ideal": ideal, "actual": actual, "prediction": prediction, "planned_hours": planned}


def _predict(actual, labels, last_actual_index):
    """Least-squares line fit through the actual remaining-hours points so far,
    extrapolated across the remaining days on the chart."""
    if last_actual_index is None or last_actual_index < 1:
        return [None] * len(labels)
    xs = [i for i in range(last_actual_index + 1) if actual[i] is not None]
    ys = [actual[i] for i in xs]
    if len(xs) < 2:
        return [None] * len(labels)

    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    if denom == 0:
        return [None] * len(labels)
    slope = sum((xs[i] - mean_x) * (ys[i] - mean_y) for i in range(n)) / denom
    intercept = mean_y - slope * mean_x

    pred = [None] * len(labels)
    for i in range(last_actual_index, len(labels)):
        pred[i] = round(max(slope * i + intercept, 0), 2)
    return pred


def effort_series(sprint):
    if not sprint["start_date"]:
        return {"labels": [], "cumulative": []}

    start = datetime.date.fromisoformat(sprint["start_date"])
    today = datetime.date.today()
    if sprint["status"] == "completed" and sprint["end_date"]:
        display_end = datetime.date.fromisoformat(sprint["end_date"])
    else:
        display_end = today

    logs = db.query(
        """SELECT log_date, SUM(hours) as h FROM time_logs
           WHERE task_id IN (SELECT id FROM tasks WHERE sprint_id=?)
           GROUP BY log_date""",
        (sprint["id"],),
    )
    logged_by_day = {row["log_date"]: row["h"] for row in logs}

    labels, cumulative_list = [], []
    cumulative = 0.0
    for day in _daterange(start, max(display_end, start)):
        cumulative += logged_by_day.get(day.isoformat(), 0)
        labels.append(day.isoformat())
        cumulative_list.append(round(cumulative, 2))
    return {"labels": labels, "cumulative": cumulative_list}
