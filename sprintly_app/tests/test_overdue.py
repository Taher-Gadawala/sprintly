"""FS2101-167: overdue = due before today (KL) and not completed."""
from datetime import timedelta

import timeutil
from timeutil import is_overdue


def _day(offset):
    return (timeutil.today_kl() + timedelta(days=offset)).isoformat()


def test_is_overdue_rules():
    assert is_overdue({"expected_delivery_date": _day(-1), "stage": "in_progress"})
    assert not is_overdue({"expected_delivery_date": _day(0), "stage": "todo"})          # due today is not overdue
    assert not is_overdue({"expected_delivery_date": _day(3), "stage": "todo"})
    assert not is_overdue({"expected_delivery_date": _day(-5), "stage": "completed"})     # finished late is not "overdue"
    assert not is_overdue({"expected_delivery_date": None, "stage": "todo"})


def test_overdue_badge_appears_on_board_and_my_tasks(world, login, make_task):
    make_task("Late one", assignee=world["m1"], due=_day(-2))
    make_task("Fine one", assignee=world["m1"], due=_day(5))
    board = login("manager@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert board.count("badge-overdue") == 1
    mine = login("member1@demo.com").get("/my-tasks").get_data(as_text=True)
    assert mine.count("badge-overdue") == 1


def test_completed_task_is_not_flagged(world, login, make_task):
    make_task("Done late", assignee=world["m1"], due=_day(-2), stage="completed")
    assert "badge-overdue" not in login("manager@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)


def test_dashboard_overdue_count_uses_the_same_rule(world, make_task):
    import auth
    import database as db
    make_task("Late", due=_day(-1)); make_task("Today", due=_day(0)); make_task("Done", due=_day(-3), stage="completed")
    manager = db.query("SELECT * FROM users WHERE id=?", (world["manager"],), one=True)
    assert auth.workspace_stats(manager)["overdue_tasks"] == 1
