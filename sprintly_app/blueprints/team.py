"""
This is an internal company tool, so there's no public sign-up -- accounts
are created by an admin (any role, any group) or by a manager (members
only, scoped to a group they manage). The very first admin account still
has to be created via seed.py or a direct database insert; everyone after
that gets added here.
"""
from flask import Blueprint, request, render_template, redirect, url_for, flash, abort

import accounts
import database as db
import invites
import mailer
from auth import login_required, current_user, managed_group_ids

bp = Blueprint("team", __name__, url_prefix="/team")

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

    return render_template(
        "team.html", users=users, groups=groups,
        can_change={u["id"] for u in users if accounts.can_change(user, u)[0]},
        open_task_counts=accounts.open_task_counts(),
        scrum_master_counts=accounts.scrum_master_counts(),
    )


def _invite_url(token):
    return url_for("auth.accept_invite", token=token, _external=True)


def _send_invite(user_row, token):
    body = (
        f"Hi {user_row['name']},\n\n"
        "You have been invited to Sprintly. Open this link to choose your own password "
        f"(it works once and expires in {invites.INVITE_HOURS} hours):\n\n"
        f"{_invite_url(token)}\n\n"
        "If you were not expecting this email you can ignore it.\n"
    )
    return mailer.send_email(user_row["email"], "You're invited to Sprintly", body)


@bp.route("/create", methods=["POST"])
@login_required
def create_user():
    user = current_user()
    if user["role"] == "member":
        abort(403)

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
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
    if not mailer.is_valid_email(email):
        errors.append("Enter a valid email address.")
    if role not in ("admin", "manager", "member"):
        errors.append("Choose a valid role.")
    if role == "member" and not group_id:
        errors.append("Members must be assigned to a group.")
    if role == "manager" and not managed_ids:
        errors.append("Managers must oversee at least one group.")
    existing = db.query("SELECT status FROM users WHERE lower(email)=?", (email,), one=True)
    if existing and existing["status"] == accounts.DEACTIVATED:
        errors.append("That email belongs to a deactivated account. Use Reactivate on the Team page instead of adding it again.")
    elif existing:
        errors.append("That email is already registered.")

    if errors:
        for e in errors:
            flash(e, "error")
        return redirect(url_for("team.index"))

    # No password is ever typed by an admin: the account starts 'pending'
    # with an unusable password until the person sets their own via the link.
    uid = db.execute(
        "INSERT INTO users (name, email, password_hash, role, group_id, status) VALUES (?, ?, ?, ?, ?, 'pending')",
        (name, email, invites.UNUSABLE_PASSWORD, role, int(group_id) if role == "member" else None),
    )
    if role == "manager":
        for gid in managed_ids:
            db.execute("INSERT OR IGNORE INTO group_managers (group_id, user_id) VALUES (?, ?)", (int(gid), uid))
    new_user = db.query("SELECT * FROM users WHERE id=?", (uid,), one=True)
    if _send_invite(new_user, invites.create_invite(uid)):
        flash(f"Invite sent to {email}.", "success")
    else:
        flash(f"{name} was added, but the invite email could not be sent. Check the SMTP settings, then use Resend invite.", "error")
    return redirect(url_for("team.index"))


@bp.route("/<int:user_id>/resend", methods=["POST"])
@login_required
def resend_invite(user_id):
    user = current_user()
    if user["role"] == "member":
        abort(403)
    target = db.query("SELECT * FROM users WHERE id=?", (user_id,), one=True)
    if target is None:
        abort(404)
    if user["role"] == "manager" and target["group_id"] not in managed_group_ids(user):
        abort(403)
    if target["status"] == accounts.DEACTIVATED:
        flash("That account is deactivated. Reactivate it first.", "error")
        return redirect(url_for("team.index"))
    if target["status"] != "pending":
        flash("That person has already set up their account.", "error")
        return redirect(url_for("team.index"))
    if _send_invite(target, invites.create_invite(user_id)):
        flash(f"New invite sent to {target['email']}. The previous link no longer works.", "success")
    else:
        flash("The invite email could not be sent. Check the SMTP settings.", "error")
    return redirect(url_for("team.index"))


def _target_or_refuse(user_id):
    """(actor, target) when the actor may deactivate/reactivate that person, else a 403/404."""
    actor = current_user()
    if actor["role"] == "member":
        abort(403)
    target = db.query("SELECT * FROM users WHERE id=?", (user_id,), one=True)
    if target is None:
        abort(404)
    allowed, reason = accounts.can_change(actor, target)
    if not allowed:
        if target["id"] == actor["id"]:
            flash(reason, "error")
            return actor, None
        abort(403)
    return actor, target


@bp.route("/<int:user_id>/deactivate", methods=["POST"])
@login_required
def deactivate_user(user_id):
    actor, target = _target_or_refuse(user_id)
    if target is None:
        return redirect(url_for("team.index"))
    if target["status"] == accounts.DEACTIVATED:
        flash(f"{target['name']} is already deactivated.", "error")
    elif accounts.last_active_admin(target):
        flash("This is the only active admin. Make another admin first, so nobody gets locked out.", "error")
    else:
        result = accounts.deactivate(target, actor)
        extra = []
        if result["tasks"]:
            extra.append(f"{result['tasks']} open task{'s' if result['tasks'] != 1 else ''} unassigned")
        if result["sprints"]:
            extra.append(f"Scrum Master cleared on {result['sprints']} sprint{'s' if result['sprints'] != 1 else ''}")
        flash(f"{target['name']} was deactivated" + (f" ({', '.join(extra)})." if extra else "."), "success")
    return redirect(url_for("team.index"))


@bp.route("/<int:user_id>/reactivate", methods=["POST"])
@login_required
def reactivate_user(user_id):
    actor, target = _target_or_refuse(user_id)
    if target is None:
        return redirect(url_for("team.index"))
    if target["status"] != accounts.DEACTIVATED:
        flash(f"{target['name']} is not deactivated.", "error")
        return redirect(url_for("team.index"))
    status = accounts.reactivate(target, actor)
    if status == accounts.PENDING:
        fresh = db.query("SELECT * FROM users WHERE id=?", (user_id,), one=True)
        if _send_invite(fresh, invites.create_invite(user_id)):
            flash(f"{target['name']} was reactivated. They never set a password, so a new invite was sent to {target['email']}.", "success")
        else:
            flash(f"{target['name']} was reactivated, but the invite email could not be sent. Use Resend invite.", "error")
    else:
        flash(f"{target['name']} was reactivated. They can log in again. Their old tasks stay unassigned.", "success")
    return redirect(url_for("team.index"))
