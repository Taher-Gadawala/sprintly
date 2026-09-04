"""
This is an internal company tool, so there's no public sign-up -- accounts
are created by an admin (any role, any group) or by a manager (members
only, scoped to a group they manage). The very first admin account still
has to be created via seed.py or a direct database insert; everyone after
that gets added here.
"""
import re
from flask import Blueprint, request, render_template, redirect, url_for, flash, abort
from werkzeug.security import generate_password_hash

import database as db
from auth import login_required, current_user, managed_group_ids

bp = Blueprint("team", __name__, url_prefix="/team")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@bp.route("")
@login_required
def index():
    user = current_user()
    if user["role"] == "member":
        abort(403)

    if user["role"] == "admin":
        users = db.query(
            """SELECT u.*, g.name as group_name FROM users u
               LEFT JOIN groups_ g ON g.id = u.group_id
               ORDER BY CASE u.role WHEN 'admin' THEN 0 WHEN 'manager' THEN 1 ELSE 2 END, u.name"""
        )
        groups = db.query("SELECT * FROM groups_ ORDER BY name")
    else:
        gids = managed_group_ids(user)
        if gids:
            placeholders = ",".join("?" * len(gids))
            users = db.query(
                f"""SELECT u.*, g.name as group_name FROM users u
                    LEFT JOIN groups_ g ON g.id = u.group_id
                    WHERE u.group_id IN ({placeholders}) ORDER BY u.name""",
                gids,
            )
            groups = db.query(f"SELECT * FROM groups_ WHERE id IN ({placeholders}) ORDER BY name", gids)
        else:
            users, groups = [], []

    return render_template("team.html", users=users, groups=groups)


@bp.route("/create", methods=["POST"])
@login_required
def create_user():
    user = current_user()
    if user["role"] == "member":
        abort(403)

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    role = request.form.get("role", "member")
    group_id = request.form.get("group_id") or None
    managed_ids = request.form.getlist("managed_groups")

    if user["role"] == "manager":
        # Managers can only add members, into a group they themselves manage.
        role = "member"
        if group_id not in {str(g) for g in managed_group_ids(user)}:
            abort(403)

    errors = []
    if not name:
        errors.append("Name is required.")
    if not EMAIL_RE.match(email):
        errors.append("Enter a valid email address.")
    if len(password) < 6:
        errors.append("Password must be at least 6 characters.")
    if role not in ("admin", "manager", "member"):
        errors.append("Choose a valid role.")
    if role == "member" and not group_id:
        errors.append("Members must be assigned to a group.")
    if role == "manager" and not managed_ids:
        errors.append("Managers must oversee at least one group.")
    if db.query("SELECT id FROM users WHERE email=?", (email,), one=True):
        errors.append("That email is already registered.")

    if errors:
        for e in errors:
            flash(e, "error")
        return redirect(url_for("team.index"))

    pw_hash = generate_password_hash(password)
    uid = db.execute(
        "INSERT INTO users (name, email, password_hash, role, group_id) VALUES (?, ?, ?, ?, ?)",
        (name, email, pw_hash, role, int(group_id) if role == "member" else None),
    )
    if role == "manager":
        for gid in managed_ids:
            db.execute("INSERT OR IGNORE INTO group_managers (group_id, user_id) VALUES (?, ?)", (int(gid), uid))
    flash(f"{name} added as {role}. Share their temporary password so they can log in and change it.", "success")
    return redirect(url_for("team.index"))
