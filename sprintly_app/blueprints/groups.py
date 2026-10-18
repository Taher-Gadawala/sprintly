import datetime
from flask import Blueprint, request, render_template, redirect, url_for, flash, abort

import database as db
import timeutil
from auth import (
    login_required, roles_required, current_user,
    can_view_group, can_manage_group, get_group_or_404,
)

bp = Blueprint("groups", __name__, url_prefix="/groups")


@bp.route("", methods=["POST"])
@roles_required("admin")
def create_group():
    name = request.form.get("name", "").strip()
    if not name:
        flash("Group name is required.", "error")
        return redirect(url_for("main.index"))
    gid = db.execute("INSERT INTO groups_ (name) VALUES (?)", (name,))
    db.log_history("group", gid, name, "created", current_user()["id"], gid)
    flash(f"Group '{name}' created.", "success")
    return redirect(url_for("main.index"))


@bp.route("/<int:group_id>")
@login_required
def view_group(group_id):
    user = current_user()
    group = get_group_or_404(group_id)
    if not can_view_group(user, group_id):
        abort(403)
    boards = db.query(
        "SELECT * FROM boards WHERE group_id=? AND deleted_at IS NULL ORDER BY created_at DESC", (group_id,)
    )
    return render_template("group.html", group=group, boards=boards, can_manage=can_manage_group(user, group_id))


@bp.route("/<int:group_id>/history")
@login_required
def group_history(group_id):
    user = current_user()
    group = get_group_or_404(group_id)
    if not can_manage_group(user, group_id):
        abort(403)
    kind = request.args.get("type", "")
    # For tasks, also fetch the task's type so the log says Story, Bug, Feature or Task instead of
    # just "task". Deleted tasks stay in the tasks table (soft delete), so their type is kept too.
    sql = """SELECT h.*, u.name as user_name, t.type as task_type FROM history_log h
             LEFT JOIN users u ON u.id = h.user_id
             LEFT JOIN tasks t ON h.entity_type = 'task' AND t.id = h.entity_id
             WHERE h.group_id=?"""
    params = [group_id]
    if kind in ("task", "sprint", "board", "group"):
        sql += " AND h.entity_type=?"
        params.append(kind)
    entries = db.query(sql + " ORDER BY h.timestamp DESC, h.id DESC LIMIT 500", params)
    cutoff = (timeutil.today_kl() - datetime.timedelta(days=30)).isoformat()
    return render_template("history.html", group=group, entries=entries, cutoff=cutoff)


@bp.route("/<int:group_id>/history/purge", methods=["POST"])
@login_required
def purge_history(group_id):
    user = current_user()
    if not can_manage_group(user, group_id):
        abort(403)
    # Same cutoff as the "(eligible for purge)" hint on the page: 30 days before today in Kuala Lumpur.
    cutoff = (timeutil.today_kl() - datetime.timedelta(days=30)).isoformat()
    db.execute("DELETE FROM history_log WHERE group_id=? AND action='deleted' AND timestamp < ?", (group_id, cutoff))
    flash("Deletion records older than 1 month were purged.", "success")
    return redirect(url_for("groups.group_history", group_id=group_id))
