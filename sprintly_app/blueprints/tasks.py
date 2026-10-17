from flask import Blueprint, request, render_template, redirect, url_for, flash, abort, jsonify

import database as db
import notifications
import sprint_members
import task_types
import validators
from auth import (
    login_required, current_user, can_create_task, can_edit_task, can_change_status, can_run_sprint, is_assignee,
    get_board_or_404, get_task_or_404,
)
from blueprints.boards import group_members

bp = Blueprint("tasks", __name__)


@bp.route("/boards/<int:board_id>/tasks", methods=["POST"])
@login_required
def create_task(board_id):
    user = current_user()
    board = get_board_or_404(board_id, user=user)
    if not can_create_task(user, board):
        abort(403)                                    # view-only members cannot add tasks
    title = request.form.get("title", "").strip()
    if not title:
        flash("Task title is required.", "error")
        return redirect(url_for("boards.view_board", board_id=board_id))
    description = request.form.get("description", "").strip()
    priority = request.form.get("priority", "medium")
    try:
        expected_hours = validators.parse_estimate(request.form.get("expected_hours"))
    except ValueError as err:
        flash(str(err), "error")
        return redirect(url_for("boards.view_board", board_id=board_id))
    expected_delivery_date = request.form.get("expected_delivery_date") or None
    if expected_delivery_date:
        try:
            expected_delivery_date = validators.check_not_in_past(expected_delivery_date, "Delivery date")
        except ValueError as err:
            flash(str(err), "error")
            return redirect(url_for("boards.view_board", board_id=board_id))
    try:
        task_type = task_types.parse(request.form.get("type"))       # blank = Task
    except ValueError as err:
        flash(str(err), "error")
        return redirect(url_for("boards.view_board", board_id=board_id))
    assignee_id = request.form.get("assignee_id") or None
    if assignee_id is not None:
        allowed = {m["id"] for m in group_members(board["group_id"])}
        if not assignee_id.isdigit() or int(assignee_id) not in allowed:
            abort(400)                              # forged id, someone from another group, or a deactivated account
        assignee_id = int(assignee_id)
    tid = db.execute(
        """INSERT INTO tasks (board_id, title, description, priority, tag, assignee_id,
           expected_hours, expected_delivery_date, created_by, type)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (board_id, title, description, priority, board["tag"], assignee_id,
         expected_hours, expected_delivery_date, user["id"], task_type),
    )
    db.log_history("task", tid, title, "created", user["id"], board["group_id"])
    if assignee_id:
        _notify_assigned(tid, user, board)
    return redirect(url_for("boards.view_board", board_id=board_id))


def _notify_assigned(task_id, actor, board):
    """Tell the new assignee, unless they assigned it to themselves (FS2101-372)."""
    task = db.query("SELECT * FROM tasks WHERE id=?", (task_id,), one=True)
    lines = [f"{actor['name']} assigned you a task on the board {board['name']}:", "", f"  {task['title']}",
             f"  Priority: {task['priority']}"]
    if task["expected_hours"]:
        lines.append(f"  Estimate: {task['expected_hours']:g} h")
    if task["expected_delivery_date"]:
        lines.append(f"  Due: {task['expected_delivery_date']}")
    lines += ["", f"Open it: {url_for('task_views.view_task', task_id=task_id, _external=True)}"]
    notifications.dispatch(notifications.message_for(
        task["assignee_id"], f"{actor['name']} assigned you: {task['title']}", "\n".join(lines), skip_user_id=actor["id"]))


def _get_sprint_for_task(task):
    if not task["sprint_id"]:
        return None
    return db.query("SELECT * FROM sprints WHERE id=?", (task["sprint_id"],), one=True)


VALID_PRIORITIES = ("low", "medium", "high", "urgent")


@bp.route("/tasks/<int:task_id>/edit", methods=["POST"])
@login_required
def edit_task(task_id):
    user = current_user()
    task, board = get_task_or_404(task_id, user=user)
    sprint = _get_sprint_for_task(task)
    if not can_edit_task(user, task, sprint):
        abort(403)
    form = request.form
    back = request.referrer or url_for("boards.view_board", board_id=task["board_id"])

    # Rule: a field is only changed if the form actually SENT it. The old code
    # read every field and saved "" for the ones the form did not contain,
    # which wiped the description and the assignee on every edit (FS2101-173).
    title = form.get("title", "").strip() or task["title"]
    description = form.get("description", "").strip() if "description" in form else task["description"]
    priority = form.get("priority", task["priority"])
    if priority not in VALID_PRIORITIES:
        priority = task["priority"]

    task_type = task["type"]
    if "type" in form:                               # same rule as above: only change what the form sent
        try:
            task_type = task_types.parse(form["type"])
        except ValueError as err:
            flash(str(err), "error")
            return redirect(back)

    expected_hours = task["expected_hours"]
    if form.get("expected_hours", "") != "":
        try:
            expected_hours = validators.parse_estimate(form["expected_hours"])
        except ValueError as err:
            flash(str(err), "error")
            return redirect(back)

    expected_delivery_date = form.get("expected_delivery_date") or task["expected_delivery_date"]
    if expected_delivery_date != task["expected_delivery_date"]:
        # Only a CHANGED date is checked, so an already-overdue task can still be renamed.
        try:
            expected_delivery_date = validators.check_not_in_past(expected_delivery_date, "Delivery date")
        except ValueError as err:
            flash(str(err), "error")
            return redirect(back)

    assignee_id = task["assignee_id"]
    if "assignee_id" in form:
        raw = form.get("assignee_id", "")
        if raw == "":
            assignee_id = None                      # explicitly "Unassigned"
        else:
            allowed = {m["id"] for m in group_members(board["group_id"])}
            unchanged = raw.isdigit() and int(raw) == task["assignee_id"]      # e.g. a finished task whose owner was deactivated
            if not raw.isdigit() or (int(raw) not in allowed and not unchanged):
                abort(400)                          # forged id / someone from another group
            assignee_id = int(raw)

    db.execute(
        """UPDATE tasks SET title=?, description=?, priority=?, expected_hours=?,
           expected_delivery_date=?, assignee_id=?, type=? WHERE id=?""",
        (title, description, priority, expected_hours, expected_delivery_date, assignee_id, task_type, task_id),
    )
    db.log_history("task", task_id, title, "updated", user["id"], board["group_id"])
    sprint_members.sync(task["sprint_id"])            # a changed assignee changes who is on the sprint
    if assignee_id and assignee_id != task["assignee_id"]:
        _notify_assigned(task_id, user, board)
    return redirect(back)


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
    sprint_members.sync(task["sprint_id"])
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
    if sprint["board_id"] != task["board_id"] or not can_run_sprint(user, sprint, board):
        abort(403)                                   # sprint planning: Scrum Master / manager only
    db.execute("UPDATE tasks SET sprint_id=? WHERE id=?", (sprint_id, task_id))
    sprint_members.sync(sprint["id"])
    db.log_history("task", task_id, task["title"], f"added to {sprint['name']}", user["id"], board["group_id"])
    if task["expected_delivery_date"] and sprint["end_date"] and task["expected_delivery_date"] > sprint["end_date"]:
        flash(f"Heads up: '{task['title']}' is due {task['expected_delivery_date']}, after the sprint ends on {sprint['end_date']}.", "warning")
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
    if not can_run_sprint(user, sprint, board):
        abort(403)
    db.execute("UPDATE tasks SET sprint_id=NULL WHERE id=?", (task_id,))
    sprint_members.sync(sprint["id"])
    db.log_history("task", task_id, task["title"], f"removed from {sprint['name']} (back to backlog)", user["id"], board["group_id"])
    return redirect(url_for("sprints.view_sprint", sprint_id=sprint["id"]))


# A task walks To Do -> In progress -> In review -> Completed. It can step back
# one stage (e.g. a reviewed task goes back to In progress) but cannot skip a stage.
ALLOWED_MOVES = {
    ("todo", "in_progress"),
    ("in_progress", "todo"),
    ("in_progress", "in_review"),
    ("in_review", "in_progress"),
    ("in_review", "completed"),
    ("completed", "in_review"),
}


def _wants_json():
    """Drag and drop sends the move with fetch() and wants a small JSON answer instead of a redirect."""
    return request.headers.get("X-Requested-With") == "fetch"


@bp.route("/tasks/<int:task_id>/move", methods=["POST"])
@login_required
def move_task(task_id):
    user = current_user()
    task, board = get_task_or_404(task_id, user=user)
    if task["sprint_id"] is None:
        abort(404)
    if not can_change_status(user, task, board):
        abort(403)                      # nobody else may move someone else's task
    sprint = _get_sprint_for_task(task)
    # Board-page kanban cards and the standalone sprint page both submit
    # this form, so send people back to wherever they came from.
    back = request.referrer or url_for("boards.view_board", board_id=task["board_id"])

    def refuse(message):
        if _wants_json():
            return jsonify(ok=False, error=message), 409
        flash(message, "error")
        return redirect(back)

    if sprint["status"] != "active":
        return refuse("Tasks can only move stages while the sprint is active.")
    new_stage = request.form.get("to", "")
    if (task["stage"], new_stage) not in ALLOWED_MOVES:
        return refuse("That move is not allowed. Tasks go To Do, then In progress, then In review, then Completed.")
    # completed_at feeds the burndown chart (FS2101-156): set when finished, cleared on reopen
    db.execute(
        "UPDATE tasks SET stage=?, completed_at=CASE WHEN ?='completed' THEN datetime('now') END WHERE id=?",
        (new_stage, new_stage, task_id),
    )
    # Every stage change is recorded, not only manager overrides.
    label = f"moved from {task['stage'].replace('_', ' ')} to {new_stage.replace('_', ' ')}"
    if not is_assignee(user, task):
        label += " (manager override)"
    db.log_history("task", task_id, task["title"], label, user["id"], board["group_id"])
    if _wants_json():
        return jsonify(ok=True, stage=new_stage)
    return redirect(back)


@bp.route("/tasks/<int:task_id>/log_time", methods=["POST"])
@login_required
def log_time(task_id):
    user = current_user()
    task, board = get_task_or_404(task_id, user=user)
    back = request.referrer or url_for("boards.view_board", board_id=task["board_id"])

    # You can only log time on your own task (managers cannot log for others:
    # logged effort has to be trustworthy for the charts).
    if not is_assignee(user, task):
        abort(403)
    sprint = _get_sprint_for_task(task)
    if sprint is None or sprint["status"] != "active":
        flash("Time can only be logged on tasks in an active sprint.", "error")
        return redirect(back)
    if task["stage"] == "completed":
        flash("This task is completed. Reopen it before logging more time.", "error")
        return redirect(back)
    try:
        hours = validators.parse_hours(request.form.get("hours"))
    except ValueError as err:
        flash(str(err), "error")
        return redirect(back)

    note = request.form.get("note", "").strip()[:500]
    db.execute(
        "INSERT INTO time_logs (task_id, user_id, hours, note, sprint_id) VALUES (?, ?, ?, ?, ?)",
        (task_id, user["id"], hours, note, task["sprint_id"]),
    )
    sprint_members.sync(task["sprint_id"])
    db.log_history("task", task_id, task["title"], f"logged {hours:g}h", user["id"], board["group_id"])
    return redirect(back)


def _own_open_entry(log_id, user):
    """Load a time entry the current user may change, or stop the request.
    Rules: only the person who logged it; and only while the sprint it was
    logged in is still active (a finished sprint's numbers are frozen so the
    reports and charts cannot be rewritten afterwards)."""
    log = db.query("SELECT * FROM time_logs WHERE id=?", (log_id,), one=True)
    if log is None:
        abort(404)
    task, board = get_task_or_404(log["task_id"], user=user)       # also checks group visibility
    if log["user_id"] != user["id"]:
        abort(403)
    sprint = db.query("SELECT status FROM sprints WHERE id=?", (log["sprint_id"],), one=True) if log["sprint_id"] else None
    if sprint is None or sprint["status"] != "active":
        return log, task, board, False
    return log, task, board, True


@bp.route("/time_logs/<int:log_id>/edit", methods=["POST"])
@login_required
def edit_time_entry(log_id):
    user = current_user()
    log, task, board, open_ = _own_open_entry(log_id, user)
    back = request.referrer or url_for("task_views.view_task", task_id=task["id"])
    if not open_:
        flash("That sprint has finished, so its time entries can no longer be changed.", "error")
        return redirect(back)
    try:
        hours = validators.parse_hours(request.form.get("hours"))
    except ValueError as err:
        flash(str(err), "error")
        return redirect(back)
    note = request.form.get("note", "").strip()[:500]
    db.execute("UPDATE time_logs SET hours=?, note=? WHERE id=?", (hours, note, log_id))
    db.log_history("task", task["id"], task["title"], f"edited a time entry ({log['hours']:g}h to {hours:g}h)",
                   user["id"], board["group_id"])
    flash("Time entry updated.", "success")
    return redirect(back)


@bp.route("/time_logs/<int:log_id>/delete", methods=["POST"])
@login_required
def delete_time_entry(log_id):
    user = current_user()
    log, task, board, open_ = _own_open_entry(log_id, user)
    back = request.referrer or url_for("task_views.view_task", task_id=task["id"])
    if not open_:
        flash("That sprint has finished, so its time entries can no longer be changed.", "error")
        return redirect(back)
    db.execute("DELETE FROM time_logs WHERE id=?", (log_id,))
    sprint_members.sync(log["sprint_id"])
    db.log_history("task", task["id"], task["title"], f"deleted a time entry ({log['hours']:g}h)",
                   user["id"], board["group_id"])
    flash("Time entry deleted.", "success")
    return redirect(back)
