from flask import Blueprint, request, render_template, redirect, url_for, flash, abort, jsonify

import database as db
import mailer
import sprint_members
import stats
import timeutil
import validators
from auth import login_required, current_user, can_manage_group, can_run_sprint, get_board_or_404, get_sprint_or_404
from blueprints.boards import group_members, my_time_entries

bp = Blueprint("sprints", __name__)


def _valid_scrum_master(board, raw_id):
    """None is fine (can be set later). Otherwise the Scrum Master must be a
    developer in THIS board's group -- a forged id gets a 400."""
    if not raw_id:
        return None
    allowed = {m["id"] for m in group_members(board["group_id"])}
    if not str(raw_id).isdigit() or int(raw_id) not in allowed:
        abort(400)
    return int(raw_id)


@bp.route("/boards/<int:board_id>/sprints", methods=["POST"])
@login_required
def create_sprint(board_id):
    user = current_user()
    board = get_board_or_404(board_id, user=user)
    if not can_manage_group(user, board["group_id"]):
        abort(403)                                   # only managers/admins plan sprints
    name = request.form.get("name", "").strip()
    if not name:
        flash("Sprint name is required.", "error")
        return redirect(url_for("boards.view_board", board_id=board_id))
    scrum_master_id = _valid_scrum_master(board, request.form.get("scrum_master_id"))
    product_owner_email = request.form.get("product_owner_email", "").strip().lower() or None
    if product_owner_email and not mailer.is_valid_email(product_owner_email):
        flash("Enter a valid product owner email address.", "error")
        return redirect(url_for("boards.view_board", board_id=board_id))
    end_date = request.form.get("end_date") or None
    if end_date:
        try:
            end_date = validators.check_after_today(end_date, "Sprint end date")
        except ValueError as err:
            flash(str(err), "error")
            return redirect(url_for("boards.view_board", board_id=board_id))
    sid = db.execute(
        """INSERT INTO sprints (board_id, name, scrum_master_id, product_owner_email, end_date)
           VALUES (?, ?, ?, ?, ?)""",
        (board_id, name, scrum_master_id, product_owner_email, end_date),
    )
    allowed = {m["id"] for m in group_members(board["group_id"])}
    for uid in request.form.getlist("member_ids"):
        if uid.isdigit() and int(uid) in allowed:      # ignore ids from outside the group
            db.execute("INSERT OR IGNORE INTO sprint_members (sprint_id, user_id) VALUES (?, ?)", (sid, int(uid)))
    sprint_members.sync(sid)
    db.log_history("sprint", sid, name, "created", user["id"], board["group_id"])
    return redirect(url_for("sprints.view_sprint", sprint_id=sid))


@bp.route("/sprints/<int:sprint_id>")
@login_required
def view_sprint(sprint_id):
    user = current_user()
    sprint, board = get_sprint_or_404(sprint_id, user=user)

    # The board page shows the board's current planning sprint directly as
    # a column, so once a sprint is done being planned there's no reason to
    # also render a duplicate standalone planning page -- send people back
    # to the board. Active sprints are different: their burndown/effort
    # charts and forecast live ONLY on this page (deliberately kept off the
    # board so the board stays a clean, chart-free column view), so an
    # active sprint always renders here rather than bouncing away.
    if sprint["status"] == "planning":
        featured = db.query(
            "SELECT id FROM sprints WHERE board_id=? AND status='planning' ORDER BY created_at DESC LIMIT 1",
            (board["id"],), one=True,
        )
        if featured and featured["id"] == sprint["id"]:
            return redirect(url_for("boards.view_board", board_id=board["id"]))

    members = db.query(
        "SELECT u.* FROM users u JOIN sprint_members sm ON sm.user_id=u.id WHERE sm.sprint_id=?", (sprint_id,)
    )
    scrum_master = (
        db.query("SELECT * FROM users WHERE id=?", (sprint["scrum_master_id"],), one=True)
        if sprint["scrum_master_id"] else None
    )
    can_manage = can_manage_group(user, board["group_id"])

    if sprint["status"] == "planning":
        backlog = db.query(
            """SELECT * FROM tasks WHERE board_id=? AND sprint_id IS NULL AND deleted_at IS NULL
               ORDER BY CASE priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END""",
            (board["id"],),
        )
        sprint_tasks = db.query("SELECT * FROM tasks WHERE sprint_id=? AND deleted_at IS NULL", (sprint_id,))
        return render_template(
            "sprint_planning.html", sprint=sprint, board=board, backlog=backlog, sprint_tasks=sprint_tasks,
            members=members, all_group_members=group_members(board["group_id"]), scrum_master=scrum_master,
            can_manage=can_manage,
        )

    tasks = db.query(
        """SELECT t.*, u.name as assignee_name,
           COALESCE((SELECT SUM(hours) FROM time_logs WHERE task_id=t.id), 0) as logged_hours
           FROM tasks t LEFT JOIN users u ON u.id=t.assignee_id
           WHERE t.sprint_id=? AND t.deleted_at IS NULL""",
        (sprint_id,),
    )
    todo = [t for t in tasks if t["stage"] == "todo"]
    in_progress = [t for t in tasks if t["stage"] == "in_progress"]
    in_review = [t for t in tasks if t["stage"] == "in_review"]
    completed = [t for t in tasks if t["stage"] == "completed"]
    total_logged = stats.sprint_logged_hours(sprint_id)
    planned_hours = stats.sprint_planned_hours(sprint_id)
    pct_complete = round(100 * len(completed) / len(tasks)) if tasks else 0
    planning_sprint = db.query(
        "SELECT * FROM sprints WHERE board_id=? AND status='planning' ORDER BY created_at DESC, id DESC LIMIT 1",
        (board["id"],), one=True,
    )
    return render_template(
        "sprint_active.html", planning_sprint=planning_sprint,
        member_effort=stats.effort_by_member(sprint_id), board_effort=stats.effort_by_member_board(board["id"]),
        sprint=sprint, board=board, todo=todo, in_progress=in_progress, in_review=in_review, completed=completed,
        members=members, scrum_master=scrum_master, total_logged=total_logged, planned_hours=planned_hours,
        can_manage=can_manage, can_run=can_run_sprint(user, sprint, board),
        my_entries=my_time_entries(user["id"], sprint_id) if sprint["status"] == "active" else {},
        pct_complete=pct_complete, task_count=len(tasks),
    )


@bp.route("/sprints/<int:sprint_id>/members", methods=["POST"])
@login_required
def add_sprint_member(sprint_id):
    sprint, board = get_sprint_or_404(sprint_id)
    if not can_manage_group(current_user(), board["group_id"]):
        abort(403)
    if sprint["status"] != "planning":
        abort(404)
    uid = request.form.get("user_id")
    if uid and uid.isdigit() and int(uid) in {m["id"] for m in group_members(board["group_id"])}:
        db.execute("INSERT OR IGNORE INTO sprint_members (sprint_id, user_id) VALUES (?, ?)", (sprint_id, int(uid)))
        person = db.query("SELECT name FROM users WHERE id=?", (int(uid),), one=True)
        db.log_history("sprint", sprint_id, sprint["name"], f"added {person['name']} to the sprint",
                       current_user()["id"], board["group_id"])
    return redirect(url_for("sprints.view_sprint", sprint_id=sprint_id))


@bp.route("/sprints/<int:sprint_id>/members/<int:user_id>/remove", methods=["POST"])
@login_required
def remove_sprint_member(sprint_id, user_id):
    """Take someone off a sprint that is still being planned (managers and admins only)."""
    user = current_user()
    sprint, board = get_sprint_or_404(sprint_id)
    if not can_manage_group(user, board["group_id"]):
        abort(403)
    back = request.referrer or url_for("sprints.view_sprint", sprint_id=sprint_id)
    if sprint["status"] != "planning":
        flash("Members can only be removed while the sprint is still in planning.", "error")
        return redirect(back)
    member = db.query(
        "SELECT u.name FROM users u JOIN sprint_members sm ON sm.user_id = u.id WHERE sm.sprint_id = ? AND u.id = ?",
        (sprint_id, user_id), one=True,
    )
    if member is None:
        abort(404)
    if sprint["scrum_master_id"] == user_id:
        flash(f"{member['name']} is the Scrum Master. Choose a different Scrum Master (Edit sprint details) before removing them.", "error")
        return redirect(back)
    tasks_left = db.query(
        "SELECT id FROM tasks WHERE sprint_id = ? AND assignee_id = ? AND deleted_at IS NULL", (sprint_id, user_id)
    )
    if tasks_left:
        flash(f"{member['name']} still has {len(tasks_left)} task(s) in this sprint. Reassign them first.", "error")
        return redirect(back)
    db.execute("DELETE FROM sprint_members WHERE sprint_id = ? AND user_id = ?", (sprint_id, user_id))
    db.log_history("sprint", sprint_id, sprint["name"], f"removed {member['name']} from the sprint", user["id"], board["group_id"])
    flash(f"{member['name']} was removed from the sprint.", "success")
    return redirect(back)


@bp.route("/sprints/<int:sprint_id>/edit", methods=["POST"])
@login_required
def edit_sprint(sprint_id):
    # Lets a sprint's name, scrum master, target end date, and product
    # owner email be updated after the initial "plan a sprint" form is
    # closed -- previously those fields were only ever set once, at
    # creation, with no way to fix a typo'd date or email afterward.
    user = current_user()
    sprint, board = get_sprint_or_404(sprint_id, user=user)
    back = request.referrer or url_for("boards.view_board", board_id=board["id"])
    if not can_manage_group(user, board["group_id"]):
        abort(403)
    if sprint["status"] != "planning":
        flash("Sprint details can only be edited while it's in planning.", "error")
        return redirect(back)
    name = request.form.get("name", "").strip() or sprint["name"]
    scrum_master_id = _valid_scrum_master(board, request.form.get("scrum_master_id"))
    end_date = request.form.get("end_date") or None
    if end_date and end_date != sprint["end_date"]:          # re-check only if it changed
        try:
            end_date = validators.check_after_today(end_date, "Sprint end date")
        except ValueError as err:
            flash(str(err), "error")
            return redirect(back)
    product_owner_email = request.form.get("product_owner_email", "").strip().lower() or None
    if product_owner_email and not mailer.is_valid_email(product_owner_email):
        flash("Enter a valid product owner email address.", "error")
        return redirect(back)
    db.execute(
        "UPDATE sprints SET name=?, scrum_master_id=?, end_date=?, product_owner_email=? WHERE id=?",
        (name, scrum_master_id, end_date, product_owner_email, sprint_id),
    )
    sprint_members.sync(sprint_id)                    # the Scrum Master may have changed
    db.log_history("sprint", sprint_id, name, "details updated", user["id"], board["group_id"])
    if scrum_master_id != sprint["scrum_master_id"]:
        sm = db.query("SELECT name FROM users WHERE id=?", (scrum_master_id,), one=True) if scrum_master_id else None
        db.log_history("sprint", sprint_id, name, f"Scrum Master changed to {sm['name'] if sm else 'nobody'}",
                       user["id"], board["group_id"])
    flash("Sprint details updated.", "success")
    return redirect(back)


@bp.route("/sprints/<int:sprint_id>/start", methods=["POST"])
@login_required
def start_sprint(sprint_id):
    user = current_user()
    sprint, board = get_sprint_or_404(sprint_id, user=user)
    back = request.referrer or url_for("boards.view_board", board_id=board["id"])
    if not can_run_sprint(user, sprint, board):
        abort(403)
    if sprint["status"] != "planning":
        flash("This sprint has already been started.", "error")      # never reset an active sprint
        return redirect(back)
    if not sprint["scrum_master_id"]:
        flash("Assign a Scrum Master before starting the sprint.", "error")
        return redirect(back)
    tasks = db.query("SELECT * FROM tasks WHERE sprint_id=? AND deleted_at IS NULL", (sprint_id,))
    if not tasks:
        flash("Add at least one task to the sprint before starting it.", "error")
        return redirect(back)
    if not sprint["end_date"]:
        flash("Set a target end date before starting the sprint.", "error")
        return redirect(back)
    try:                                              # the date may have passed while the sprint sat in planning
        validators.check_after_today(sprint["end_date"], "Sprint end date")
    except ValueError:
        flash("The target end date has already passed. Edit the sprint and pick a new end date.", "error")
        return redirect(back)
    unassigned = [t["title"] for t in tasks if not t["assignee_id"]]
    if unassigned:
        # A warning, not a block: but nobody except a manager can complete these.
        flash(f"{len(unassigned)} task(s) have no assignee: " + ", ".join(unassigned)
              + ". Only a manager can complete unassigned tasks.", "warning")
    planned = sum(t["expected_hours"] or 0 for t in tasks)
    db.execute(
        "UPDATE sprints SET status='active', start_date=?, started_at=datetime('now'), planned_hours=? WHERE id=?",
        (timeutil.today_kl().isoformat(), planned, sprint_id),
    )
    sprint_members.sync(sprint_id)
    db.log_history("sprint", sprint_id, sprint["name"], "started", user["id"], board["group_id"])
    # Starting a sprint from the board page should keep you on the board --
    # that's where you'll see it switch from a Planning column to live
    # In Progress / Completed columns. Starting from the standalone
    # planning page (an older/non-featured sprint) returns you there.
    return redirect(back)


@bp.route("/sprints/<int:sprint_id>/complete", methods=["POST"])
@login_required
def complete_sprint(sprint_id):
    user = current_user()
    sprint, board = get_sprint_or_404(sprint_id, user=user)
    if not can_run_sprint(user, sprint, board):
        abort(403)
    if sprint["status"] != "active":
        flash("Only an active sprint can be completed.", "error")
        return redirect(url_for("sprints.view_sprint", sprint_id=sprint_id))
    # What happens to tasks that did not get finished? By default they go back
    # to the backlog; the Scrum Master can instead move them into the next
    # planning sprint. Never silently left behind in a closed sprint.
    carry = request.form.get("carry", "backlog")
    target = None
    if carry == "next":
        target = db.query(
            "SELECT * FROM sprints WHERE board_id=? AND status='planning' ORDER BY created_at DESC, id DESC LIMIT 1",
            (board["id"],), one=True,
        )
        if target is None:
            flash("There is no planning sprint to move the unfinished tasks into. Plan a sprint first, or return them to the backlog.", "error")
            return redirect(request.referrer or url_for("sprints.view_sprint", sprint_id=sprint_id))
    unfinished = db.query(
        "SELECT id, title FROM tasks WHERE sprint_id=? AND deleted_at IS NULL AND stage != 'completed'", (sprint_id,)
    )

    # One transaction: either the sprint closes AND its tasks move, or nothing changes.
    with db.connection() as conn:
        # completed_at records WHEN it finished; end_date stays the original target
        # so the ideal burndown line is not rewritten after the fact.
        conn.execute("UPDATE sprints SET status='completed', completed_at=datetime('now') WHERE id=?", (sprint_id,))
        for t in unfinished:
            conn.execute(
                "UPDATE tasks SET sprint_id=?, stage='todo', completed_at=NULL WHERE id=?",
                (target["id"] if target else None, t["id"]),
            )
            conn.execute(
                "INSERT INTO sprint_carryover (task_id, from_sprint_id, to_sprint_id) VALUES (?, ?, ?)",
                (t["id"], sprint_id, target["id"] if target else None),
            )

    db.log_history("sprint", sprint_id, sprint["name"], "completed", user["id"], board["group_id"])
    sprint_members.sync(target["id"] if target else None)      # carried-over tasks bring their assignees along
    destination = f"sprint {target['name']}" if target else "the backlog"
    for t in unfinished:
        db.log_history("task", t["id"], t["title"], f"carried over from {sprint['name']} to {destination}",
                       user["id"], board["group_id"])
    if unfinished:
        flash(f"{len(unfinished)} unfinished task(s) moved to {destination}.", "success")
    return redirect(url_for("sprints.view_sprint", sprint_id=sprint_id))


@bp.route("/sprints/<int:sprint_id>/burndown.json")
@login_required
def burndown_json(sprint_id):
    sprint, board = get_sprint_or_404(sprint_id)
    return jsonify(stats.burndown_series(sprint))


@bp.route("/sprints/<int:sprint_id>/member_effort.json")
@login_required
def member_effort_json(sprint_id):
    sprint, board = get_sprint_or_404(sprint_id)
    return jsonify({"sprint": stats.effort_by_member(sprint_id), "board": stats.effort_by_member_board(board["id"])})


@bp.route("/sprints/<int:sprint_id>/effort.json")
@login_required
def effort_json(sprint_id):
    sprint, board = get_sprint_or_404(sprint_id)
    return jsonify(stats.effort_series(sprint))
