import os
import re
import random
import string
import datetime

from flask import Flask, request, render_template, redirect, url_for, flash, session, abort, jsonify
from werkzeug.security import generate_password_hash, check_password_hash

import database as db
import stats
from auth import (
    login_required, roles_required, current_user,
    can_view_group, can_manage_group, can_edit_task, managed_group_ids,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me-before-deploying")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@app.context_processor
def inject_globals():
    return dict(current_user=current_user())


def group_members(group_id):
    return db.query("SELECT * FROM users WHERE group_id=? ORDER BY name", (group_id,))


def generate_tag(name):
    letters = "".join(ch for ch in name.upper() if ch.isalpha())[:3] or "TSK"
    digits = "".join(random.choices(string.digits, k=3))
    return f"{letters}-{digits}"


# ---------------------------------------------------------------- auth ----

@app.route("/register", methods=["GET", "POST"])
def register():
    groups = db.query("SELECT * FROM groups_ ORDER BY name")
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        role = request.form.get("role")
        group_id = request.form.get("group_id") or None
        managed_ids = request.form.getlist("managed_groups")

        errors = []
        if not name:
            errors.append("Name is required.")
        if not EMAIL_RE.match(email):
            errors.append("Enter a valid email address.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters.")
        if password != confirm:
            errors.append("Passwords do not match.")
        if role not in ("admin", "manager", "member"):
            errors.append("Choose a valid role.")
        if role == "member" and not group_id:
            errors.append("Members must select a group.")
        if role == "manager" and not managed_ids:
            errors.append("Managers must oversee at least one group.")
        if db.query("SELECT id FROM users WHERE email=?", (email,), one=True):
            errors.append("That email is already registered.")

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("register.html", groups=groups, form=request.form)

        pw_hash = generate_password_hash(password)
        uid = db.execute(
            "INSERT INTO users (name, email, password_hash, role, group_id) VALUES (?, ?, ?, ?, ?)",
            (name, email, pw_hash, role, int(group_id) if role == "member" else None),
        )
        if role == "manager":
            for gid in managed_ids:
                db.execute("INSERT OR IGNORE INTO group_managers (group_id, user_id) VALUES (?, ?)", (int(gid), uid))
        flash("Account created. You can log in now.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", groups=groups, form={})


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = db.query("SELECT * FROM users WHERE email=?", (email,), one=True)
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("index"))
        flash("Incorrect email or password.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ------------------------------------------------------------ dashboard ----

@app.route("/")
@login_required
def index():
    user = current_user()
    if user["role"] == "member":
        return redirect(url_for("view_group", group_id=user["group_id"]))
    if user["role"] == "admin":
        groups = db.query("SELECT * FROM groups_ ORDER BY name")
    else:
        gids = managed_group_ids(user)
        groups = []
        if gids:
            placeholders = ",".join("?" * len(gids))
            groups = db.query(f"SELECT * FROM groups_ WHERE id IN ({placeholders}) ORDER BY name", gids)
    return render_template("dashboard.html", groups=groups)


# ---------------------------------------------------------------- groups ----

@app.route("/groups", methods=["POST"])
@roles_required("admin")
def create_group():
    name = request.form.get("name", "").strip()
    if not name:
        flash("Group name is required.", "error")
        return redirect(url_for("index"))
    gid = db.execute("INSERT INTO groups_ (name) VALUES (?)", (name,))
    db.log_history("group", gid, name, "created", current_user()["id"], gid)
    flash(f"Group '{name}' created.", "success")
    return redirect(url_for("index"))


@app.route("/groups/<int:group_id>")
@login_required
def view_group(group_id):
    user = current_user()
    group = db.query("SELECT * FROM groups_ WHERE id=?", (group_id,), one=True)
    if group is None:
        abort(404)
    if not can_view_group(user, group_id):
        abort(403)
    boards = db.query(
        "SELECT * FROM boards WHERE group_id=? AND deleted_at IS NULL ORDER BY created_at DESC", (group_id,)
    )
    return render_template(
        "group.html", group=group, boards=boards, can_manage=can_manage_group(user, group_id)
    )


@app.route("/groups/<int:group_id>/history")
@login_required
def group_history(group_id):
    user = current_user()
    group = db.query("SELECT * FROM groups_ WHERE id=?", (group_id,), one=True)
    if group is None:
        abort(404)
    if not can_manage_group(user, group_id):
        abort(403)
    entries = db.query(
        """SELECT h.*, u.name as user_name FROM history_log h
           LEFT JOIN users u ON u.id = h.user_id
           WHERE h.group_id=? ORDER BY h.timestamp DESC""",
        (group_id,),
    )
    cutoff = (datetime.date.today() - datetime.timedelta(days=30)).isoformat()
    return render_template("history.html", group=group, entries=entries, cutoff=cutoff)


@app.route("/groups/<int:group_id>/history/purge", methods=["POST"])
@login_required
def purge_history(group_id):
    user = current_user()
    if not can_manage_group(user, group_id):
        abort(403)
    cutoff = (datetime.date.today() - datetime.timedelta(days=30)).isoformat()
    db.execute(
        "DELETE FROM history_log WHERE group_id=? AND action='deleted' AND timestamp < ?", (group_id, cutoff)
    )
    flash("Deletion records older than 1 month were purged.", "success")
    return redirect(url_for("group_history", group_id=group_id))


# ---------------------------------------------------------------- boards ----

@app.route("/groups/<int:group_id>/boards", methods=["POST"])
@login_required
def create_board(group_id):
    user = current_user()
    if not can_view_group(user, group_id):
        abort(403)
    name = request.form.get("name", "").strip()
    if not name:
        flash("Board name is required.", "error")
        return redirect(url_for("view_group", group_id=group_id))
    tag = generate_tag(name)
    bid = db.execute(
        "INSERT INTO boards (group_id, name, tag, created_by) VALUES (?, ?, ?, ?)",
        (group_id, name, tag, user["id"]),
    )
    db.log_history("board", bid, name, "created", user["id"], group_id)
    return redirect(url_for("view_board", board_id=bid))


@app.route("/boards/<int:board_id>")
@login_required
def view_board(board_id):
    user = current_user()
    board = db.query("SELECT * FROM boards WHERE id=? AND deleted_at IS NULL", (board_id,), one=True)
    if board is None:
        abort(404)
    if not can_view_group(user, board["group_id"]):
        abort(403)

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
    sprints = db.query("SELECT * FROM sprints WHERE board_id=? ORDER BY created_at DESC", (board_id,))
    members = group_members(board["group_id"])
    return render_template(
        "board.html", board=board, backlog=backlog, sprints=sprints, members=members,
        sort=sort, can_manage=can_manage_group(user, board["group_id"]),
    )


@app.route("/boards/<int:board_id>/edit", methods=["POST"])
@login_required
def edit_board(board_id):
    user = current_user()
    board = db.query("SELECT * FROM boards WHERE id=?", (board_id,), one=True)
    if board is None:
        abort(404)
    if not can_view_group(user, board["group_id"]):
        abort(403)
    name = request.form.get("name", "").strip()
    if name:
        db.execute("UPDATE boards SET name=? WHERE id=?", (name, board_id))
        db.log_history("board", board_id, name, "updated", user["id"], board["group_id"])
    return redirect(url_for("view_board", board_id=board_id))


@app.route("/boards/<int:board_id>/regenerate_tag", methods=["POST"])
@login_required
def regenerate_tag(board_id):
    user = current_user()
    board = db.query("SELECT * FROM boards WHERE id=?", (board_id,), one=True)
    if board is None:
        abort(404)
    if not can_view_group(user, board["group_id"]):
        abort(403)
    tag = generate_tag(board["name"])
    db.execute("UPDATE boards SET tag=? WHERE id=?", (tag, board_id))
    return redirect(url_for("view_board", board_id=board_id))


@app.route("/boards/<int:board_id>/delete", methods=["POST"])
@login_required
def delete_board(board_id):
    user = current_user()
    board = db.query("SELECT * FROM boards WHERE id=?", (board_id,), one=True)
    if board is None:
        abort(404)
    if not can_manage_group(user, board["group_id"]):  # manager/admin only
        abort(403)
    db.execute("UPDATE boards SET deleted_at=datetime('now') WHERE id=?", (board_id,))
    db.log_history("board", board_id, board["name"], "deleted", user["id"], board["group_id"])
    flash(f"Board '{board['name']}' deleted.", "success")
    return redirect(url_for("view_group", group_id=board["group_id"]))


# ---------------------------------------------------------------- tasks ----

@app.route("/boards/<int:board_id>/tasks", methods=["POST"])
@login_required
def create_task(board_id):
    user = current_user()
    board = db.query("SELECT * FROM boards WHERE id=?", (board_id,), one=True)
    if board is None:
        abort(404)
    if not can_view_group(user, board["group_id"]):
        abort(403)
    title = request.form.get("title", "").strip()
    if not title:
        flash("Task title is required.", "error")
        return redirect(url_for("view_board", board_id=board_id))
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
    return redirect(url_for("view_board", board_id=board_id))


@app.route("/tasks/<int:task_id>/edit", methods=["POST"])
@login_required
def edit_task(task_id):
    user = current_user()
    task = db.query("SELECT * FROM tasks WHERE id=?", (task_id,), one=True)
    if task is None:
        abort(404)
    sprint = db.query("SELECT * FROM sprints WHERE id=?", (task["sprint_id"],), one=True) if task["sprint_id"] else None
    board = db.query("SELECT * FROM boards WHERE id=?", (task["board_id"],), one=True)
    if not can_view_group(user, board["group_id"]):
        abort(403)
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
    return redirect(request.referrer or url_for("view_board", board_id=task["board_id"]))


@app.route("/tasks/<int:task_id>/delete", methods=["POST"])
@login_required
def delete_task(task_id):
    user = current_user()
    task = db.query("SELECT * FROM tasks WHERE id=?", (task_id,), one=True)
    if task is None:
        abort(404)
    sprint = db.query("SELECT * FROM sprints WHERE id=?", (task["sprint_id"],), one=True) if task["sprint_id"] else None
    board = db.query("SELECT * FROM boards WHERE id=?", (task["board_id"],), one=True)
    if not can_edit_task(user, task, sprint):
        abort(403)
    db.execute("UPDATE tasks SET deleted_at=datetime('now') WHERE id=?", (task_id,))
    db.log_history("task", task_id, task["title"], "deleted", user["id"], board["group_id"])
    flash("Task deleted.", "success")
    return redirect(request.referrer or url_for("view_board", board_id=task["board_id"]))


@app.route("/tasks/<int:task_id>/assign_sprint", methods=["POST"])
@login_required
def assign_task_to_sprint(task_id):
    user = current_user()
    task = db.query("SELECT * FROM tasks WHERE id=?", (task_id,), one=True)
    if task is None:
        abort(404)
    board = db.query("SELECT * FROM boards WHERE id=?", (task["board_id"],), one=True)
    if not can_view_group(user, board["group_id"]):
        abort(403)
    sprint_id = request.form.get("sprint_id")
    sprint = db.query("SELECT * FROM sprints WHERE id=?", (sprint_id,), one=True)
    if sprint is None or sprint["status"] != "planning":
        flash("Tasks can only be added to a sprint while it's in planning.", "error")
        return redirect(url_for("view_board", board_id=task["board_id"]))
    db.execute("UPDATE tasks SET sprint_id=? WHERE id=?", (sprint_id, task_id))
    return redirect(url_for("view_sprint", sprint_id=sprint_id))


@app.route("/tasks/<int:task_id>/move", methods=["POST"])
@login_required
def move_task(task_id):
    user = current_user()
    task = db.query("SELECT * FROM tasks WHERE id=?", (task_id,), one=True)
    if task is None or task["sprint_id"] is None:
        abort(404)
    sprint = db.query("SELECT * FROM sprints WHERE id=?", (task["sprint_id"],), one=True)
    board = db.query("SELECT * FROM boards WHERE id=?", (task["board_id"],), one=True)
    if not can_view_group(user, board["group_id"]):
        abort(403)
    if sprint["status"] != "active":
        flash("Tasks can only move stages while the sprint is active.", "error")
        return redirect(url_for("view_sprint", sprint_id=sprint["id"]))
    new_stage = "completed" if task["stage"] == "in_progress" else "in_progress"
    db.execute("UPDATE tasks SET stage=? WHERE id=?", (new_stage, task_id))
    return redirect(url_for("view_sprint", sprint_id=sprint["id"]))


@app.route("/tasks/<int:task_id>/log_time", methods=["POST"])
@login_required
def log_time(task_id):
    user = current_user()
    task = db.query("SELECT * FROM tasks WHERE id=?", (task_id,), one=True)
    if task is None:
        abort(404)
    board = db.query("SELECT * FROM boards WHERE id=?", (task["board_id"],), one=True)
    if not can_view_group(user, board["group_id"]):
        abort(403)
    try:
        hours = float(request.form.get("hours"))
    except (TypeError, ValueError):
        flash("Enter a valid number of hours.", "error")
        return redirect(url_for("view_sprint", sprint_id=task["sprint_id"]))
    note = request.form.get("note", "").strip()
    db.execute(
        "INSERT INTO time_logs (task_id, user_id, hours, note) VALUES (?, ?, ?, ?)",
        (task_id, user["id"], hours, note),
    )
    return redirect(url_for("view_sprint", sprint_id=task["sprint_id"]))


# -------------------------------------------------------------- sprints ----

@app.route("/boards/<int:board_id>/sprints", methods=["POST"])
@login_required
def create_sprint(board_id):
    user = current_user()
    board = db.query("SELECT * FROM boards WHERE id=?", (board_id,), one=True)
    if board is None:
        abort(404)
    if not can_view_group(user, board["group_id"]):
        abort(403)
    name = request.form.get("name", "").strip()
    if not name:
        flash("Sprint name is required.", "error")
        return redirect(url_for("view_board", board_id=board_id))
    scrum_master_id = request.form.get("scrum_master_id") or None
    product_owner_email = request.form.get("product_owner_email", "").strip() or None
    end_date = request.form.get("end_date") or None
    sid = db.execute(
        """INSERT INTO sprints (board_id, name, scrum_master_id, product_owner_email, end_date)
           VALUES (?, ?, ?, ?, ?)""",
        (board_id, name, scrum_master_id, product_owner_email, end_date),
    )
    for uid in request.form.getlist("member_ids"):
        db.execute("INSERT OR IGNORE INTO sprint_members (sprint_id, user_id) VALUES (?, ?)", (sid, uid))
    db.log_history("sprint", sid, name, "created", user["id"], board["group_id"])
    return redirect(url_for("view_sprint", sprint_id=sid))


@app.route("/sprints/<int:sprint_id>")
@login_required
def view_sprint(sprint_id):
    user = current_user()
    sprint = db.query("SELECT * FROM sprints WHERE id=?", (sprint_id,), one=True)
    if sprint is None:
        abort(404)
    board = db.query("SELECT * FROM boards WHERE id=?", (sprint["board_id"],), one=True)
    if not can_view_group(user, board["group_id"]):
        abort(403)

    members = db.query(
        "SELECT u.* FROM users u JOIN sprint_members sm ON sm.user_id=u.id WHERE sm.sprint_id=?", (sprint_id,)
    )
    scrum_master = (
        db.query("SELECT * FROM users WHERE id=?", (sprint["scrum_master_id"],), one=True)
        if sprint["scrum_master_id"] else None
    )
    all_group_members = group_members(board["group_id"])

    if sprint["status"] == "planning":
        backlog = db.query(
            """SELECT * FROM tasks WHERE board_id=? AND sprint_id IS NULL AND deleted_at IS NULL
               ORDER BY CASE priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END""",
            (board["id"],),
        )
        sprint_tasks = db.query("SELECT * FROM tasks WHERE sprint_id=? AND deleted_at IS NULL", (sprint_id,))
        return render_template(
            "sprint_planning.html", sprint=sprint, board=board, backlog=backlog, sprint_tasks=sprint_tasks,
            members=members, all_group_members=all_group_members, scrum_master=scrum_master,
            can_manage=can_manage_group(user, board["group_id"]),
        )

    tasks = db.query(
        """SELECT t.*, u.name as assignee_name,
           COALESCE((SELECT SUM(hours) FROM time_logs WHERE task_id=t.id), 0) as logged_hours
           FROM tasks t LEFT JOIN users u ON u.id=t.assignee_id
           WHERE t.sprint_id=? AND t.deleted_at IS NULL""",
        (sprint_id,),
    )
    in_progress = [t for t in tasks if t["stage"] == "in_progress"]
    completed = [t for t in tasks if t["stage"] == "completed"]
    total_logged = sum(t["logged_hours"] for t in tasks)
    return render_template(
        "sprint_active.html", sprint=sprint, board=board, in_progress=in_progress, completed=completed,
        members=members, scrum_master=scrum_master, total_logged=total_logged,
        can_manage=can_manage_group(user, board["group_id"]),
    )


@app.route("/sprints/<int:sprint_id>/members", methods=["POST"])
@login_required
def add_sprint_member(sprint_id):
    user = current_user()
    sprint = db.query("SELECT * FROM sprints WHERE id=?", (sprint_id,), one=True)
    if sprint is None or sprint["status"] != "planning":
        abort(404)
    board = db.query("SELECT * FROM boards WHERE id=?", (sprint["board_id"],), one=True)
    if not can_view_group(user, board["group_id"]):
        abort(403)
    uid = request.form.get("user_id")
    if uid:
        db.execute("INSERT OR IGNORE INTO sprint_members (sprint_id, user_id) VALUES (?, ?)", (sprint_id, uid))
    return redirect(url_for("view_sprint", sprint_id=sprint_id))


@app.route("/sprints/<int:sprint_id>/start", methods=["POST"])
@login_required
def start_sprint(sprint_id):
    user = current_user()
    sprint = db.query("SELECT * FROM sprints WHERE id=?", (sprint_id,), one=True)
    if sprint is None:
        abort(404)
    board = db.query("SELECT * FROM boards WHERE id=?", (sprint["board_id"],), one=True)
    if not can_view_group(user, board["group_id"]):
        abort(403)
    tasks = db.query("SELECT * FROM tasks WHERE sprint_id=? AND deleted_at IS NULL", (sprint_id,))
    if not tasks:
        flash("Add at least one task to the sprint before starting it.", "error")
        return redirect(url_for("view_sprint", sprint_id=sprint_id))
    if not sprint["end_date"]:
        flash("Set a target end date before starting the sprint.", "error")
        return redirect(url_for("view_sprint", sprint_id=sprint_id))
    planned = sum(t["expected_hours"] or 0 for t in tasks)
    db.execute(
        "UPDATE sprints SET status='active', start_date=date('now'), planned_hours=? WHERE id=?",
        (planned, sprint_id),
    )
    db.log_history("sprint", sprint_id, sprint["name"], "started", user["id"], board["group_id"])
    return redirect(url_for("view_sprint", sprint_id=sprint_id))


@app.route("/sprints/<int:sprint_id>/complete", methods=["POST"])
@login_required
def complete_sprint(sprint_id):
    user = current_user()
    sprint = db.query("SELECT * FROM sprints WHERE id=?", (sprint_id,), one=True)
    if sprint is None:
        abort(404)
    board = db.query("SELECT * FROM boards WHERE id=?", (sprint["board_id"],), one=True)
    if not can_view_group(user, board["group_id"]):
        abort(403)
    db.execute("UPDATE sprints SET status='completed', end_date=date('now') WHERE id=?", (sprint_id,))
    db.log_history("sprint", sprint_id, sprint["name"], "completed", user["id"], board["group_id"])
    return redirect(url_for("view_sprint", sprint_id=sprint_id))


@app.route("/sprints/<int:sprint_id>/burndown.json")
@login_required
def burndown_json(sprint_id):
    user = current_user()
    sprint = db.query("SELECT * FROM sprints WHERE id=?", (sprint_id,), one=True)
    if sprint is None:
        abort(404)
    board = db.query("SELECT * FROM boards WHERE id=?", (sprint["board_id"],), one=True)
    if not can_view_group(user, board["group_id"]):
        abort(403)
    return jsonify(stats.burndown_series(sprint))


@app.route("/sprints/<int:sprint_id>/effort.json")
@login_required
def effort_json(sprint_id):
    user = current_user()
    sprint = db.query("SELECT * FROM sprints WHERE id=?", (sprint_id,), one=True)
    if sprint is None:
        abort(404)
    board = db.query("SELECT * FROM boards WHERE id=?", (sprint["board_id"],), one=True)
    if not can_view_group(user, board["group_id"]):
        abort(403)
    return jsonify(stats.effort_series(sprint))


if __name__ == "__main__":
    if not os.path.exists(db.DB_PATH):
        db.init_db()
        print("Database created at", db.DB_PATH)
    app.run(debug=True)
