from flask import Blueprint, request, render_template, redirect, url_for, flash, abort

import database as db
from auth import login_required, current_user, can_edit_task, get_board_or_404, get_task_or_404

bp = Blueprint("tasks", __name__)


@bp.route("/boards/<int:board_id>/tasks", methods=["POST"])
@login_required
def create_task(board_id):
    user = current_user()
    board = get_board_or_404(board_id, user=user)
    title = request.form.get("title", "").strip()
    if not title:
        flash("Task title is required.", "error")
        return redirect(url_for("boards.view_board", board_id=board_id))
    description = request.form.get("description", "").strip()
    priority = request.form.get("priority", "medium")
    expected_hours = float(request.form.get("expected_hours") or 0)
    expected_delivery_date = request.form.get("expected_delivery_date") or None
    assignee_id = request.form.get("assignee_id") or None
    tid = db.execute(
        """INSERT INTO tasks (board_id, title, description, priority, tag, assignee_id,
           expected_hours, expected_delivery_date, created_by)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (board_id, title, description, priority, board["tag"], assignee_id,
         expected_hours, expected_delivery_date, user["id"]),
    )
    db.log_history("task", tid, title, "created", user["id"], board["group_id"])
    return redirect(url_for("boards.view_board", board_id=board_id))


def _get_sprint_for_task(task):
    if not task["sprint_id"]:
        return None
    return db.query("SELECT * FROM sprints WHERE id=?", (task["sprint_id"],), one=True)


@bp.route("/tasks/<int:task_id>/edit", methods=["POST"])
@login_required
def edit_task(task_id):
    user = current_user()
    task, board = get_task_or_404(task_id, user=user)
    sprint = _get_sprint_for_task(task)
    if not can_edit_task(user, task, sprint):
        abort(403)
    title = request.form.get("title", "").strip() or task["title"]
    description = request.form.get("description", "").strip()
    priority = request.form.get("priority", task["priority"])
    expected_hours = float(request.form.get("expected_hours") or task["expected_hours"] or 0)
    expected_delivery_date = request.form.get("expected_delivery_date") or task["expected_delivery_date"]
    assignee_id = request.form.get("assignee_id") or None
    db.execute(
        """UPDATE tasks SET title=?, description=?, priority=?, expected_hours=?,
           expected_delivery_date=?, assignee_id=? WHERE id=?""",
        (title, description, priority, expected_hours, expected_delivery_date, assignee_id, task_id),
    )
    db.log_history("task", task_id, title, "updated", user["id"], board["group_id"])
    return redirect(request.referrer or url_for("boards.view_board", board_id=task["board_id"]))


@bp.route("/tasks/<int:task_id>/delete", methods=["POST"])
@login_required
def delete_task(task_id):
    user = current_user()
    task, board = get_task_or_404(task_id, user=user)
    sprint = _get_sprint_for_task(task)
    if not can_edit_task(user, task, sprint):
        abort(403)
    db.execute("UPDATE tasks SET deleted_at=datetime('now') WHERE id=?", (task_id,))
    db.log_history("task", task_id, task["title"], "deleted", user["id"], board["group_id"])
    flash("Task deleted.", "success")
    return redirect(request.referrer or url_for("boards.view_board", board_id=task["board_id"]))


@bp.route("/tasks/<int:task_id>/assign_sprint", methods=["POST"])
@login_required
def assign_task_to_sprint(task_id):
    user = current_user()
    task, board = get_task_or_404(task_id, user=user)
    sprint_id = request.form.get("sprint_id")
    sprint = db.query("SELECT * FROM sprints WHERE id=?", (sprint_id,), one=True)
    if sprint is None or sprint["status"] != "planning":
        flash("Tasks can only be added to a sprint while it's in planning.", "error")
        return redirect(url_for("boards.view_board", board_id=task["board_id"]))
    db.execute("UPDATE tasks SET sprint_id=? WHERE id=?", (sprint_id, task_id))
    return redirect(url_for("sprints.view_sprint", sprint_id=sprint_id))


@bp.route("/tasks/<int:task_id>/remove_from_sprint", methods=["POST"])
@login_required
def remove_from_sprint(task_id):
    user = current_user()
    task, board = get_task_or_404(task_id, user=user)
    sprint = _get_sprint_for_task(task)
    if sprint is None or sprint["status"] != "planning":
        flash("Tasks can only be sent back to the backlog while their sprint is in planning.", "error")
        return redirect(url_for("boards.view_board", board_id=task["board_id"]))
    db.execute("UPDATE tasks SET sprint_id=NULL WHERE id=?", (task_id,))
    return redirect(url_for("sprints.view_sprint", sprint_id=sprint["id"]))


@bp.route("/tasks/<int:task_id>/move", methods=["POST"])
@login_required
def move_task(task_id):
    user = current_user()
    task, board = get_task_or_404(task_id, user=user)
    if task["sprint_id"] is None:
        abort(404)
    sprint = _get_sprint_for_task(task)
    # Board-page kanban cards and the standalone sprint page both submit
    # this form, so send people back to wherever they came from rather
    # than a fixed destination -- that keeps board-page actions on the
    # board, and sprint-page actions on the sprint page.
    back = request.referrer or url_for("boards.view_board", board_id=task["board_id"])
    if sprint["status"] != "active":
        flash("Tasks can only move stages while the sprint is active.", "error")
        return redirect(back)
    new_stage = "completed" if task["stage"] == "in_progress" else "in_progress"
    db.execute("UPDATE tasks SET stage=? WHERE id=?", (new_stage, task_id))
    return redirect(back)


@bp.route("/tasks/<int:task_id>/log_time", methods=["POST"])
@login_required
def log_time(task_id):
    user = current_user()
    task, board = get_task_or_404(task_id, user=user)
    back = request.referrer or url_for("boards.view_board", board_id=task["board_id"])
    try:
        hours = float(request.form.get("hours"))
    except (TypeError, ValueError):
        flash("Enter a valid number of hours.", "error")
        return redirect(back)
    note = request.form.get("note", "").strip()
    db.execute(
        "INSERT INTO time_logs (task_id, user_id, hours, note) VALUES (?, ?, ?, ?)",
        (task_id, user["id"], hours, note),
    )
    return redirect(back)
