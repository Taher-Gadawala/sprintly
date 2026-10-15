"""Sprint completion forecast (FS2101-301). Pure functions: no database, so every number can be tested.

THE METHOD (details and a worked example: docs/PREDICTION.md)
  1. Take the sprint's remaining work (hours) at the END of each calendar day, in Kuala Lumpur time,
     from the start day until today. That gives one number per day.
  2. Fit a straight line through those daily numbers (ordinary least squares).
     Its slope is the burn rate: hours of work finished per day.
  3. Start from where the sprint stands NOW and follow that burn rate forward:
        days left of work = remaining now / burn rate
  4. Compare the predicted finish date with the sprint's target end date:
        on or before it -> "On track", after it -> "At risk" (with the hours that would be left).
  FALLBACK: with fewer than MIN_DAYS days of data a trend means nothing, so no prediction is made.
  The forecast line simply follows the ideal pace and the message says it is too early.

It is a statistical projection, not a trained machine-learning model, and it says so on the page.
"""
import math
from datetime import timedelta

import timeutil

MIN_DAYS = 3                  # fewer daily points than this = too early to predict
MIN_BURN = 0.05               # hours/day; below this the sprint is treated as "not moving"
TOLERANCE_HOURS = 0.5         # up to this much left on the end date still counts as on track


def daily_remaining(timeline, planned, start_dt, cutoff):
    """[(KL date, remaining hours at the end of that day)] from the start day to the cutoff day.
    `timeline` is [(UTC datetime, remaining after that event)], oldest first (stats._remaining_timeline)."""
    day = start_dt.astimezone(timeutil.KL).date()
    last = max(cutoff.astimezone(timeutil.KL).date(), day)        # a cutoff before the start still gives one day
    values = []
    while day <= last:
        end_of_day = min(timeutil.kl_day_end_utc(day), cutoff)
        remaining = planned
        for when, left in timeline:
            if when > end_of_day:
                break
            remaining = left
        values.append((day, remaining))
        day += timedelta(days=1)
    return values


def burn_rate(daily_values):
    """Hours finished per day: minus the least-squares slope through the daily remaining numbers."""
    n = len(daily_values)
    if n < 2:
        return 0.0
    mean_x, mean_y = (n - 1) / 2, sum(daily_values) / n
    denominator = sum((x - mean_x) ** 2 for x in range(n))
    slope = sum((x - mean_x) * (y - mean_y) for x, y in enumerate(daily_values)) / denominator
    return round(-slope, 4)


def _ideal_y(planned, total_hours, x):
    return round(max(planned - planned * x / total_hours, 0), 2) if total_hours else 0.0


def _nice(day):
    return f"{day:%a} {day.day} {day:%b}"


def forecast(daily, planned, end_date, total_hours, cutoff_x, display_end_x):
    """Everything the chart and the message need.

    daily          [(date, remaining at end of day)] from daily_remaining()
    end_date       the sprint's target end (a date)
    total_hours    hours between the sprint start and the end of the target day
    cutoff_x       where "now" sits on the chart's hours-since-start axis
    display_end_x  right edge of the chart
    """
    end_x = max(display_end_x, cutoff_x)
    values = [v for _, v in daily]
    today = daily[-1][0]
    current = values[-1]
    days_to_end = max((end_date - today).days, 0)
    base = {"days_of_data": len(values), "min_days": MIN_DAYS, "remaining_now": round(current, 2)}

    if current <= 0:
        line = [{"x": cutoff_x, "y": 0}, {"x": end_x, "y": 0}]
        return {**base, "method": "none", "status": "done", "burn_per_day": None, "predicted_finish": None,
                "remaining_at_end": 0, "line": line, "message": "All planned work is complete."}

    if len(values) < MIN_DAYS:
        line = [{"x": cutoff_x, "y": _ideal_y(planned, total_hours, cutoff_x)}, {"x": end_x, "y": _ideal_y(planned, total_hours, end_x)}]
        return {**base, "method": "ideal", "status": "early", "burn_per_day": None, "predicted_finish": None,
                "remaining_at_end": None, "line": line,
                "message": f"Too early to predict: {len(values)} day{'s' if len(values) != 1 else ''} of data so far, "
                           f"the forecast needs {MIN_DAYS}. The dashed line follows the ideal pace for now."}

    rate = burn_rate(values)
    if rate < MIN_BURN:
        line = [{"x": cutoff_x, "y": round(current, 2)}, {"x": end_x, "y": round(current, 2)}]
        return {**base, "method": "regression", "status": "at_risk", "burn_per_day": max(rate, 0.0), "predicted_finish": None,
                "remaining_at_end": round(current, 2), "line": line,
                "message": f"At risk: remaining work is not going down, so no finish date can be predicted. {current:g}h still open."}

    days_needed = current / rate
    finish = today + timedelta(days=math.ceil(days_needed))
    left_at_end = round(max(current - rate * days_to_end, 0), 2)
    points = [{"x": cutoff_x, "y": round(current, 2)}]
    zero_x = cutoff_x + days_needed * 24
    if zero_x < end_x:
        points += [{"x": round(zero_x, 3), "y": 0}, {"x": end_x, "y": 0}]
    else:
        points.append({"x": end_x, "y": round(max(current - rate * (end_x - cutoff_x) / 24, 0), 2)})
    base.update(method="regression", burn_per_day=round(rate, 2), predicted_finish=finish.isoformat(),
                remaining_at_end=left_at_end, line=points)
    if left_at_end <= TOLERANCE_HOURS:
        early = (end_date - finish).days
        when = "on the target date" if early <= 0 else f"{early} day{'s' if early != 1 else ''} before the target"
        return {**base, "status": "on_track",
                "message": f"On track: at about {rate:.1f}h of work finished per day, the sprint should finish around {_nice(finish)}, {when} ({_nice(end_date)})."}
    return {**base, "status": "at_risk",
            "message": f"At risk: at about {rate:.1f}h per day, around {left_at_end:g}h would still be open on {_nice(end_date)}; "
                       f"the work would finish around {_nice(finish)}."}


def backtest(daily_values):
    """How good would the model have been on this sprint? For each day from MIN_DAYS on, predict the NEXT day's
    remaining work from the days so far and compare with what really happened.
    Returns {'samples', 'model_mae', 'naive_mae'} (mean absolute error in hours; naive = "tomorrow = today")."""
    errors, naive = [], []
    for k in range(MIN_DAYS - 1, len(daily_values) - 1):
        rate = max(burn_rate(daily_values[: k + 1]), 0.0)
        predicted = max(daily_values[k] - rate, 0)
        errors.append(abs(predicted - daily_values[k + 1]))
        naive.append(abs(daily_values[k] - daily_values[k + 1]))
    if not errors:
        return {"samples": 0, "model_mae": None, "naive_mae": None}
    return {"samples": len(errors), "model_mae": round(sum(errors) / len(errors), 2), "naive_mae": round(sum(naive) / len(naive), 2)}
