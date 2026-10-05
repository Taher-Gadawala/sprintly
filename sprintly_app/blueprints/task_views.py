"""Read-only task detail page: everything about one task in one place."""
from flask import Blueprint, abort, render_template

import database as db
from auth import login_required, current_user, can_edit_task, can_change_status, get_task_or_404

bp = Blueprint("task_views", __name__)


@bp.route("/tasks/<int:task_id>")
@login_required
def view_task(task_id):
    user = current_user()
    task, board = get_task_or_404(task_id, user=user)       # 403 if you cannot see this group
    if task["deleted_at"]:
        abort(404)

    detail = db.query(
        """SELECT t.*, a.name AS assignee_name, c.name AS creator_name,
                  s.name AS sprint_name, s.status AS sprint_status
           FROM tasks t
           LEFT JOIN users a ON a.id = t.assignee_id
           LEFT JOIN users c ON c.id = t.created_by
           LEFT JOIN sprints s ON s.id = t.sprint_id
           WHERE t.id = ?""",
        (task_id,), one=True,
    )
    time_entries = db.query(
        """SELECT l.*, u.name AS user_name, s.status AS sprint_status FROM time_logs l
           LEFT JOIN users u ON u.id = l.user_id
           LEFT JOIN sprints s ON s.id = l.sprint_id
           WHERE l.task_id = ? ORDER BY l.created_at DESC""",
        (task_id,),
    )
    history = db.query(
        """SELECT h.*, u.name AS user_name FROM history_log h
           LEFT JOIN users u ON u.id = h.user_id
           WHERE h.entity_type = 'task' AND h.entity_id = ?
           ORDER BY h.timestamp DESC LIMIT 50""",
        (task_id,),
    )
    sprint = (db.query("SELECT * FROM sprints WHERE id=?", (task["sprint_id"],), one=True)
              if task["sprint_id"] else None)
    return render_template(
        "task_detail.html", task=detail, board=board, time_entries=time_entries, history=history,
        logged_hours=round(sum(e["hours"] for e in time_entries), 2),
        can_edit=can_edit_task(user, task, sprint), can_move=can_change_status(user, task, board),
    )
