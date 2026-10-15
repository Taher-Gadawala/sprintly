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


STAGE_ORDER = ("todo", "in_progress", "in_review", "completed")
STAGE_LABELS = {"todo": "To Do", "in_progress": "In progress", "in_review": "In review", "completed": "Completed",
                None: "Not recorded"}


def stage_label(stage):
    """'in_review' -> 'In review'; None (an old sprint, before stages were saved) -> 'Not recorded'."""
    return STAGE_LABELS.get(stage, "Not recorded")


def stage_groups(completed, still_open, carried):
    """Every task of the sprint grouped by the stage it ended in: count, estimated hours and share of all tasks.
    Tasks carried over from a sprint finished before stages were saved fall into 'Not recorded'
    (shown only when there are any)."""
    buckets = {stage: [] for stage in STAGE_ORDER}
    buckets[None] = []
    for t in completed:
        buckets["completed"].append(t)
    for t in still_open:
        buckets[t["stage"]].append(t)
    for t in carried:
        stage = t["stage_at_completion"]
        buckets[stage if stage in STAGE_ORDER else None].append(t)
    total = sum(len(rows) for rows in buckets.values())
    groups = []
    for stage in (*STAGE_ORDER, None):
        rows = buckets[stage]
        if stage is None and not rows:
            continue
        groups.append({
            "stage": stage, "label": stage_label(stage), "count": len(rows),
            "hours": round(sum(t["expected_hours"] or 0 for t in rows), 2),
            "percent": round(100 * len(rows) / total) if total else 0,
        })
    return groups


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
        """SELECT t.id, t.title, t.type, t.expected_hours, a.name AS assignee_name, c.to_sprint_id, s.name AS to_sprint_name,
                  c.stage_at_completion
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
        "by_stage": stage_groups(completed, still_open, carried),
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
