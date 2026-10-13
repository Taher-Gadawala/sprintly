"""Sprint report: what was planned, what really happened, who did the work,
and what was carried over. Pure read-only; all numbers come from the same
helpers the charts use, so the report cannot disagree with them."""
from flask import Blueprint, flash, redirect, render_template, url_for

import database as db
import stats
import task_types
import timeutil
from auth import login_required, get_sprint_or_404

bp = Blueprint("reports", __name__)


def type_counts(completed, still_open, carried):
    """One row per task type (all four, even when 0): how many tasks, how many finished."""
    rows = []
    for value in task_types.VALUES:
        done = sum(1 for t in completed if t["type"] == value)
        total = done + sum(1 for t in still_open if t["type"] == value) + sum(1 for t in carried if t["type"] == value)
        rows.append({"type": value, "label": task_types.LABELS[value], "total": total, "completed": done})
    return rows


def sprint_report(sprint):
    sid = sprint["id"]
    in_sprint = db.query(
        """SELECT t.*, a.name AS assignee_name FROM tasks t LEFT JOIN users a ON a.id = t.assignee_id
           WHERE t.sprint_id = ? AND t.deleted_at IS NULL ORDER BY t.title""",
        (sid,),
    )
    completed = [t for t in in_sprint if t["stage"] == "completed"]
    still_open = [t for t in in_sprint if t["stage"] != "completed"]          # only while the sprint is still running
    carried = db.query(
        """SELECT t.id, t.title, t.type, t.expected_hours, a.name AS assignee_name, c.to_sprint_id, s.name AS to_sprint_name
           FROM sprint_carryover c JOIN tasks t ON t.id = c.task_id
           LEFT JOIN users a ON a.id = t.assignee_id LEFT JOIN sprints s ON s.id = c.to_sprint_id
           WHERE c.from_sprint_id = ? AND t.deleted_at IS NULL ORDER BY t.title""",
        (sid,),
    )
    planned = stats.sprint_planned_hours(sid)
    actual = stats.sprint_logged_hours(sid)
    total_tasks = len(completed) + len(still_open) + len(carried)
    started = timeutil.parse_db_utc(sprint["started_at"]) if sprint["started_at"] else None
    finished = timeutil.parse_db_utc(sprint["completed_at"]) if sprint["completed_at"] else timeutil.now_utc()
    return {
        "by_type": type_counts(completed, still_open, carried),
        "planned_hours": planned,
        "actual_hours": actual,
        "variance_hours": round(actual - planned, 2),
        "completed": completed,
        "completed_hours": round(sum(t["expected_hours"] or 0 for t in completed), 2),
        "carried": carried,
        "still_open": still_open,
        "total_tasks": total_tasks,
        "completion_rate": round(100 * len(completed) / total_tasks) if total_tasks else 0,
        "by_member": stats.effort_by_member(sid),
        "days": max((finished - started).days, 0) if started else None,
    }


@bp.route("/sprints/<int:sprint_id>/report")
@login_required
def view_report(sprint_id):
    sprint, board = get_sprint_or_404(sprint_id)
    if sprint["status"] == "planning":
        flash("A sprint report is available once the sprint has started.", "error")
        return redirect(url_for("boards.view_board", board_id=board["id"]))
    return render_template("sprint_report.html", sprint=sprint, board=board, r=sprint_report(sprint))
