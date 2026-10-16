import random
import string
from flask import Blueprint, request, render_template, redirect, url_for, flash, abort, jsonify

import database as db
import stats
import task_types
import velocity
from auth import login_required, current_user, can_view_group, can_manage_group, can_run_sprint, get_board_or_404

bp = Blueprint("boards", __name__)


def generate_tag(name):
    letters = "".join(ch for ch in name.upper() if ch.isalpha())[:3] or "TSK"
    digits = "".join(random.choices(string.digits, k=3))
    return f"{letters}-{digits}"


def my_time_entries(user_id, sprint_id):
    """{task_id: [time entries]} that THIS person logged in this sprint, newest first.
    The board card's Log time popup lists them so a mistake can be corrected or undone."""
    entries = {}
    for row in db.query(
        """SELECT id, task_id, hours, note, created_at FROM time_logs
           WHERE user_id = ? AND sprint_id = ? ORDER BY created_at DESC, id DESC""",
        (user_id, sprint_id),
    ):
        entries.setdefault(row["task_id"], []).append(row)
    return entries


def group_members(group_id):
    """People who can be given work in this group. Deactivated accounts are left out, so they never
    appear in an assignee or Scrum Master list and a forged id for one is refused."""
    return db.query("SELECT * FROM users WHERE group_id=? AND status != 'deactivated' ORDER BY name", (group_id,))


@bp.route("/groups/<int:group_id>/boards", methods=["POST"])
@login_required
def create_board(group_id):
    user = current_user()
    if not can_view_group(user, group_id):
        abort(403)
    name = request.form.get("name", "").strip()
    if not name:
        flash("Board name is required.", "error")
        return redirect(url_for("groups.view_group", group_id=group_id))
    tag = generate_tag(name)
    bid = db.execute(
        "INSERT INTO boards (group_id, name, tag, created_by) VALUES (?, ?, ?, ?)",
        (group_id, name, tag, user["id"]),
    )
    db.log_history("board", bid, name, "created", user["id"], group_id)
    return redirect(url_for("boards.view_board", board_id=bid))


VALID_PRIORITIES = ("low", "medium", "high", "urgent")


def _read_filters():
    """Filters come from the URL (?q=&assignee=&priority=) so a filtered board can be bookmarked or shared."""
    priority = request.args.get("priority", "")
    task_type = request.args.get("type", "")
    return {
        "q": request.args.get("q", "").strip()[:100],
        "assignee": request.args.get("assignee", ""),          # '', 'me', 'unassigned' or a user id
        "priority": priority if priority in VALID_PRIORITIES else "",
        "type": task_type if task_type in task_types.VALUES else "",     # '', bug, task, feature or us
    }


def _matches(task, f, user):
    q = f["q"].lower()
    if q and q not in (task["title"] or "").lower() and q not in (task["description"] or "").lower():
        return False
    if f["priority"] and task["priority"] != f["priority"]:
        return False
    if f["type"] and task["type"] != f["type"]:
        return False
    who = f["assignee"]
    if who == "me":
        return task["assignee_id"] == user["id"]
    if who == "unassigned":
        return task["assignee_id"] is None
    if who.isdigit():
        return task["assignee_id"] == int(who)
    return True


@bp.route("/boards/<int:board_id>")
@login_required
def view_board(board_id):
    user = current_user()
    board = get_board_or_404(board_id, user=user)

    sort = request.args.get("sort", "priority")
    order_sql = {
        "priority": "CASE t.priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, t.created_at DESC",
        "recent": "t.created_at DESC",
    }.get(sort, "t.created_at DESC")

    backlog = db.query(
        f"""SELECT t.*, u.name as assignee_name FROM tasks t
            LEFT JOIN users u ON u.id = t.assignee_id
            WHERE t.board_id=? AND t.sprint_id IS NULL AND t.deleted_at IS NULL
            ORDER BY {order_sql}""",
        (board_id,),
    )
    members = group_members(board["group_id"])
    ctx = _current_sprint_context(board_id, request.args.get("sprint"))

    # Filters only change what is SHOWN; the totals and charts stay about the whole sprint.
    filters = _read_filters()
    filters_active = any(filters.values())
    if filters_active:
        backlog = [t for t in backlog if _matches(t, filters, user)]
        for key in ("planning_tasks", "todo", "in_progress", "in_review", "completed"):
            ctx[key] = [t for t in ctx[key] if _matches(t, filters, user)]
    # What THIS user may do to the sprints on the page (templates hide the rest)
    can_run_planning = bool(ctx["planning_sprint"]) and can_run_sprint(user, ctx["planning_sprint"], board)
    can_run_active = bool(ctx["active_sprint"]) and can_run_sprint(user, ctx["active_sprint"], board)

    return render_template(
        "board.html", board=board, backlog=backlog, sort=sort, members=members,
        can_manage=can_manage_group(user, board["group_id"]),
        can_run_planning=can_run_planning, can_run_active=can_run_active,
        filters=filters, filters_active=filters_active,
        my_entries=my_time_entries(user["id"], ctx["active_sprint"]["id"]) if ctx["active_sprint"] else {},
        permissions={r["user_id"]: ("edit" if r["can_edit"] else "view")
                     for r in db.query("SELECT * FROM board_permissions WHERE board_id=?", (board_id,))},
        **ctx,
    )


@bp.route("/boards/<int:board_id>/velocity.json")
@login_required
def velocity_json(board_id):
    """Chart data for the board page: planned vs completed hours of the last completed sprints."""
    board = get_board_or_404(board_id)
    return jsonify(velocity.board_velocity(board["id"]))


def _sprint_participants(sprint_id):
    members = db.query(
        "SELECT u.* FROM users u JOIN sprint_members sm ON sm.user_id=u.id WHERE sm.sprint_id=?", (sprint_id,)
    )
    return members


def _pick_active_sprint(active_sprints, requested):
    """The sprint to show: the one named in ?sprint= if it is really one of this board's
    ACTIVE sprints, otherwise the newest. A wrong or forged number just gives the default."""
    if requested and str(requested).isdigit():
        for sprint in active_sprints:
            if sprint["id"] == int(requested):
                return sprint
    return active_sprints[0] if active_sprints else None


def _current_sprint_context(board_id, selected_sprint_id=None):
    """Data for the board's featured planning sprint (if any) and the SELECTED
    active sprint (if any) -- the ones shown directly as columns on the
    unified board page. When a board has several active sprints, tabs let
    people switch (?sprint=<id>); the newest one is shown by default.
    Older/other sprints are listed separately so nothing is lost."""
    planning_sprint = db.query(
        "SELECT * FROM sprints WHERE board_id=? AND status='planning' ORDER BY created_at DESC LIMIT 1",
        (board_id,), one=True,
    )
    active_sprints = db.query(
        "SELECT * FROM sprints WHERE board_id=? AND status='active' ORDER BY created_at DESC, id DESC",
        (board_id,),
    )
    active_sprint = _pick_active_sprint(active_sprints, selected_sprint_id)

    planning_tasks, planning_members, planning_scrum_master = [], [], None
    if planning_sprint:
        planning_tasks = db.query(
            """SELECT t.*, u.name AS assignee_name FROM tasks t
               LEFT JOIN users u ON u.id = t.assignee_id
               WHERE t.sprint_id=? AND t.deleted_at IS NULL
               ORDER BY CASE t.priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END""",
            (planning_sprint["id"],),
        )
        planning_members = _sprint_participants(planning_sprint["id"])
        if planning_sprint["scrum_master_id"]:
            planning_scrum_master = db.query(
                "SELECT * FROM users WHERE id=?", (planning_sprint["scrum_master_id"],), one=True
            )

    todo, in_progress, in_review, completed = [], [], [], []
    active_members, active_scrum_master = [], None
    total_logged, pct_complete, task_count, planned_hours = 0, 0, 0, 0
    if active_sprint:
        tasks = db.query(
            """SELECT t.*, u.name as assignee_name,
               COALESCE((SELECT SUM(hours) FROM time_logs WHERE task_id=t.id), 0) as logged_hours
               FROM tasks t LEFT JOIN users u ON u.id=t.assignee_id
               WHERE t.sprint_id=? AND t.deleted_at IS NULL""",
            (active_sprint["id"],),
        )
        todo = [t for t in tasks if t["stage"] == "todo"]
        in_progress = [t for t in tasks if t["stage"] == "in_progress"]
        in_review = [t for t in tasks if t["stage"] == "in_review"]
        completed = [t for t in tasks if t["stage"] == "completed"]
        total_logged = stats.sprint_logged_hours(active_sprint["id"])
        planned_hours = stats.sprint_planned_hours(active_sprint["id"])
        task_count = len(tasks)
        pct_complete = round(100 * len(completed) / task_count) if task_count else 0
        active_members = _sprint_participants(active_sprint["id"])
        if active_sprint["scrum_master_id"]:
            active_scrum_master = db.query(
                "SELECT * FROM users WHERE id=?", (active_sprint["scrum_master_id"],), one=True
            )

    # Every active sprint has its own tab, so only planning (non-featured) and finished sprints are "other".
    featured_ids = {s["id"] for s in [planning_sprint, *active_sprints] if s}
    all_sprints = db.query("SELECT * FROM sprints WHERE board_id=? ORDER BY created_at DESC, id DESC", (board_id,))
    other_sprints = [s for s in all_sprints if s["id"] not in featured_ids]

    return dict(
        planning_sprint=planning_sprint, planning_tasks=planning_tasks,
        planning_members=planning_members, planning_scrum_master=planning_scrum_master,
        active_sprint=active_sprint, active_sprints=active_sprints, todo=todo, in_progress=in_progress, in_review=in_review, completed=completed,
        active_members=active_members, active_scrum_master=active_scrum_master,
        total_logged=total_logged, planned_hours=planned_hours, pct_complete=pct_complete, task_count=task_count,
        other_sprints=other_sprints,
    )


@bp.route("/boards/<int:board_id>/edit", methods=["POST"])
@login_required
def edit_board(board_id):
    board = get_board_or_404(board_id, require_manage=True)
    name = request.form.get("name", "").strip()
    if name:
        db.execute("UPDATE boards SET name=? WHERE id=?", (name, board_id))
        db.log_history("board", board_id, name, "updated", current_user()["id"], board["group_id"])
    return redirect(url_for("boards.view_board", board_id=board_id))


@bp.route("/boards/<int:board_id>/regenerate_tag", methods=["POST"])
@login_required
def regenerate_tag(board_id):
    board = get_board_or_404(board_id, require_manage=True)
    tag = generate_tag(board["name"])
    db.execute("UPDATE boards SET tag=? WHERE id=?", (tag, board_id))
    return redirect(url_for("boards.view_board", board_id=board_id))


@bp.route("/boards/<int:board_id>/permissions", methods=["POST"])
@login_required
def save_permissions(board_id):
    """Manager sets, per teammate: default / can edit any task / view only."""
    user = current_user()
    board = get_board_or_404(board_id, require_manage=True)
    for m in group_members(board["group_id"]):          # only people in this group; forged ids are ignored
        choice = request.form.get(f"perm_{m['id']}", "default")
        if choice == "default":
            db.execute("DELETE FROM board_permissions WHERE board_id=? AND user_id=?", (board_id, m["id"]))
        elif choice in ("edit", "view"):
            db.execute(
                "INSERT OR REPLACE INTO board_permissions (board_id, user_id, can_edit) VALUES (?, ?, ?)",
                (board_id, m["id"], 1 if choice == "edit" else 0),
            )
    db.log_history("board", board_id, board["name"], "permissions updated", user["id"], board["group_id"])
    flash("Permissions saved.", "success")
    return redirect(url_for("boards.view_board", board_id=board_id))


@bp.route("/boards/<int:board_id>/delete", methods=["POST"])
@login_required
def delete_board(board_id):
    user = current_user()
    board = get_board_or_404(board_id, user=user, require_manage=True)  # manager/admin only
    db.execute("UPDATE boards SET deleted_at=datetime('now') WHERE id=?", (board_id,))
    db.log_history("board", board_id, board["name"], "deleted", user["id"], board["group_id"])
    flash(f"Board '{board['name']}' deleted.", "success")
    return redirect(url_for("groups.view_group", group_id=board["group_id"]))
