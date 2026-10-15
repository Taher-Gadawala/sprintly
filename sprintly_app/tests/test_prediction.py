"""FS2101-303: the sprint forecast, tested with fixed numbers (the same ones as docs/PREDICTION.md)."""
from datetime import date, datetime, timedelta, timezone

import pytest

import database as db
import prediction
import stats
from tests.conftest import sprint_row

END = date(2026, 10, 20)
TOTAL = 216                                  # Mon 12 Oct 00:00 to the end of Tue 20 Oct = 9 days


def _daily(values, first=date(2026, 10, 12)):
    return [(first + timedelta(days=i), v) for i, v in enumerate(values)]


# ---- the burn rate ----

def test_burn_rate_is_minus_the_least_squares_slope():
    assert prediction.burn_rate([40, 36, 31, 27]) == 4.4            # worked example in the docs
    assert prediction.burn_rate([10, 8, 6, 4, 2]) == 2.0            # perfectly straight
    assert prediction.burn_rate([10, 10, 10]) == 0
    assert prediction.burn_rate([5, 7, 9]) == -2.0                  # work growing = negative burn
    assert prediction.burn_rate([5]) == 0.0


# ---- the verdicts ----

def test_worked_example_is_at_risk_with_5_hours_open():
    f = prediction.forecast(_daily([40, 36, 31, 27]), 40, END, TOTAL, 86, TOTAL)
    assert f["status"] == "at_risk" and f["method"] == "regression"
    assert f["burn_per_day"] == 4.4 and f["predicted_finish"] == "2026-10-22" and f["remaining_at_end"] == 5.0
    assert f["message"] == ("At risk: at about 4.4h per day, around 5h would still be open on Tue 20 Oct; "
                            "the work would finish around Thu 22 Oct.")
    assert f["line"][0] == {"x": 86, "y": 27} and f["line"][-1] == {"x": 216, "y": 3.17}


def test_fast_pace_is_on_track():
    f = prediction.forecast(_daily([40, 32, 24, 16]), 40, END, TOTAL, 86, TOTAL)       # 8h/day, 16h left, 2 days of work
    assert f["status"] == "on_track" and f["burn_per_day"] == 8.0 and f["predicted_finish"] == "2026-10-17"
    assert f["remaining_at_end"] == 0
    assert f["message"].startswith("On track: at about 8.0h of work finished per day")
    assert "3 days before the target" in f["message"]
    assert f["line"][1]["y"] == 0 and f["line"][-1] == {"x": 216, "y": 0}              # reaches zero, then stays there


def test_finishing_exactly_on_the_end_date_is_on_track():
    f = prediction.forecast(_daily([30, 25, 20, 15, 10]), 30, END, TOTAL, 110, TOTAL)   # now = Fri 16, 5h/day, 10h left = 2 days
    assert f["status"] == "on_track" and f["predicted_finish"] == "2026-10-18"
    f2 = prediction.forecast(_daily([40, 38, 36, 34]), 40, date(2026, 10, 22), TOTAL, 86, TOTAL)   # 2h/day, 34h left
    assert f2["status"] == "at_risk"


def test_tolerance_of_half_an_hour_counts_as_on_track():
    # 4.4h/day, 27h left, 5 days to the end: 22h burnt -> 5h left (at risk). With a later end it is fine:
    f = prediction.forecast(_daily([40, 36, 31, 27]), 40, date(2026, 10, 21), TOTAL, 86, TOTAL)
    assert f["remaining_at_end"] == 0.6 and f["status"] == "at_risk"
    f = prediction.forecast(_daily([40, 36, 31, 27]), 40, date(2026, 10, 22), TOTAL, 86, TOTAL)
    assert f["remaining_at_end"] == 0 and f["status"] == "on_track"


def test_no_progress_is_at_risk_with_no_finish_date():
    f = prediction.forecast(_daily([40, 40, 40, 40]), 40, END, TOTAL, 86, TOTAL)
    assert f["status"] == "at_risk" and f["predicted_finish"] is None and "not going down" in f["message"]
    growing = prediction.forecast(_daily([30, 32, 35, 40]), 40, END, TOTAL, 86, TOTAL)
    assert growing["status"] == "at_risk" and growing["burn_per_day"] == 0.0


def test_nothing_remaining_is_done():
    f = prediction.forecast(_daily([40, 20, 0]), 40, END, TOTAL, 60, TOTAL)
    assert f["status"] == "done" and f["message"] == "All planned work is complete."


def test_a_sprint_past_its_end_date_is_at_risk():
    f = prediction.forecast(_daily([40, 36, 31, 27, 24, 20, 17, 14, 11, 9, 7]), 40, END, TOTAL, 260, 260)
    assert f["status"] == "at_risk" and f["predicted_finish"] > "2026-10-20"


# ---- the fallback ----

@pytest.mark.parametrize("days, word", [(1, "1 day "), (2, "2 days ")])
def test_under_three_days_no_prediction_is_made(days, word):
    f = prediction.forecast(_daily([40, 36][:days]), 40, END, TOTAL, 20, TOTAL)
    assert f["status"] == "early" and f["method"] == "ideal" and f["burn_per_day"] is None and f["predicted_finish"] is None
    assert word in f["message"] and "needs 3" in f["message"] and "ideal pace" in f["message"]
    ideal_at_end = f["line"][-1]
    assert ideal_at_end == {"x": 216, "y": 0}                          # follows the ideal line down to zero at the end
    assert f["line"][0]["y"] == round(40 - 40 * 20 / 216, 2)


def test_exactly_three_days_is_enough():
    assert prediction.forecast(_daily([40, 36, 31]), 40, END, TOTAL, 60, TOTAL)["method"] == "regression"


# ---- daily numbers from the event timeline ----

def test_daily_remaining_takes_the_last_value_of_each_kl_day():
    kl = timezone(timedelta(hours=8))
    start = datetime(2026, 10, 12, 0, 0, tzinfo=kl).astimezone(timezone.utc)
    cutoff = datetime(2026, 10, 14, 15, 0, tzinfo=kl).astimezone(timezone.utc)
    timeline = [
        (datetime(2026, 10, 12, 10, 0, tzinfo=kl).astimezone(timezone.utc), 36),
        (datetime(2026, 10, 12, 22, 0, tzinfo=kl).astimezone(timezone.utc), 34),      # same day: the later one wins
        (datetime(2026, 10, 14, 9, 0, tzinfo=kl).astimezone(timezone.utc), 30),
    ]
    assert prediction.daily_remaining(timeline, 40, start, cutoff) == [
        (date(2026, 10, 12), 34), (date(2026, 10, 13), 34), (date(2026, 10, 14), 30)]


def test_a_late_night_log_belongs_to_the_kuala_lumpur_day_not_the_utc_day():
    kl = timezone(timedelta(hours=8))
    start = datetime(2026, 10, 12, 0, 0, tzinfo=kl).astimezone(timezone.utc)
    cutoff = datetime(2026, 10, 13, 12, 0, tzinfo=kl).astimezone(timezone.utc)
    late = datetime(2026, 10, 12, 23, 30, tzinfo=kl).astimezone(timezone.utc)      # 15:30 UTC, still the 12th in KL
    assert prediction.daily_remaining([(late, 30)], 40, start, cutoff)[0] == (date(2026, 10, 12), 30)


def test_cutoff_before_start_still_gives_one_day():
    start = datetime(2026, 10, 12, 8, 0, tzinfo=timezone.utc)
    assert len(prediction.daily_remaining([], 10, start, start - timedelta(hours=5))) == 1


# ---- the back-test ----

def test_backtest_numbers_are_fixed():
    result = prediction.backtest([40, 36, 31, 27, 22, 20, 15])
    assert result == {"samples": 4, "model_mae": 1.11, "naive_mae": 4.0}
    assert prediction.backtest([40, 36, 31]) == {"samples": 0, "model_mae": None, "naive_mae": None}


# ---- wired into the chart data ----

def _sprint_with_hours(world, make_task, days_of_work):
    today_utc = datetime.now(timezone.utc)
    start = today_utc - timedelta(days=len(days_of_work))
    sid = db.execute(
        "INSERT INTO sprints (board_id,name,status,start_date,started_at,end_date) VALUES (?,?,?,?,?,?)",
        (world["board"], "S", "active", start.date().isoformat(), start.strftime("%Y-%m-%d %H:%M:%S"),
         (today_utc + timedelta(days=5)).date().isoformat()))
    task = make_task("Big", sprint_id=sid, expected_hours=100)
    for i, hours in enumerate(days_of_work):
        when = (start + timedelta(days=i + 1) - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
        db.execute("INSERT INTO time_logs (task_id,user_id,hours,sprint_id,created_at) VALUES (?,?,?,?,?)", (task, world["m1"], hours, sid, when))
    return sid


def test_burndown_data_carries_the_prediction_and_the_forecast_line(world, make_task):
    sid = _sprint_with_hours(world, make_task, [10, 10, 10, 10])
    data = stats.burndown_series(sprint_row(sid))
    assert data["prediction"]["method"] == "regression" and data["prediction"]["days_of_data"] >= 4
    assert data["prediction"]["status"] in ("on_track", "at_risk")
    assert len(data["forecast"]) >= 2 and data["forecast"][0]["x"] <= data["forecast"][-1]["x"]
    assert "line" not in data["prediction"]


def test_a_brand_new_sprint_says_too_early(world, make_sprint, make_task):
    sid = make_sprint(status="active")
    make_task("A", sprint_id=sid, expected_hours=8)
    data = stats.burndown_series(sprint_row(sid))
    assert data["prediction"]["status"] == "early" and "Too early" in data["prediction"]["message"]


def test_sprint_without_a_start_has_no_prediction(world):
    sid = db.execute("INSERT INTO sprints (board_id,name,status) VALUES (?,?,?)", (world["board"], "P", "planning"))
    assert stats.burndown_series(sprint_row(sid))["prediction"] is None


def test_json_endpoint_and_sprint_page_show_the_message_area(world, login, make_sprint, make_task):
    sid = make_sprint(status="active")
    make_task("A", sprint_id=sid, expected_hours=8)
    client = login("manager@demo.com")
    assert client.get(f"/sprints/{sid}/burndown.json").get_json()["prediction"]["status"] == "early"
    page = client.get(f"/sprints/{sid}").get_data(as_text=True)
    assert 'id="forecastStatus"' in page and "not a trained machine-learning model" in page


def test_chart_script_prints_the_message():
    import os
    js = open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "js", "charts.js")).read()
    assert "showPrediction(data.prediction)" in js and "forecastStatus" in js


# ---- the report command ----

def test_prediction_report_lists_each_started_sprint(world, make_sprint, make_task, app):
    sid = make_sprint(status="completed", name="Sprint One")
    db.execute("UPDATE sprints SET started_at='2026-10-01 01:00:00', start_date='2026-10-01', end_date='2026-10-06', completed_at='2026-10-06 10:00:00' WHERE id=?", (sid,))
    task = make_task("A", sprint_id=sid, expected_hours=20)
    for day in ("02", "03", "04", "05"):
        db.execute("INSERT INTO time_logs (task_id,user_id,hours,sprint_id,created_at) VALUES (?,?,?,?,?)", (task, world["m1"], 4, sid, f"2026-10-{day} 03:00:00"))
    result = app.test_cli_runner().invoke(args=["prediction-report"])
    assert result.exit_code == 0 and "Sprint One" in result.output and "Model error" in result.output
    assert " 6 " in result.output.split("Sprint One")[1]                        # six days: 1 Oct to 6 Oct
