"""
Login/logout only -- this is an internal company tool, so there's no
public self-registration. See blueprints/team.py for how accounts get
created (admin/manager-driven, from inside the app).
"""
from flask import Blueprint, request, render_template, redirect, url_for, flash, session
from werkzeug.security import check_password_hash, generate_password_hash

import database as db
import invites
import lockout
import mailer
import notifications
import passwords
import resets
from auth import login_required, current_user

bp = Blueprint("auth", __name__)


# Checked against when the email is unknown, so a wrong email takes as long as a wrong password.
_DUMMY_HASH = generate_password_hash("not-a-real-password")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not email or not password:
            flash("Enter both your email and your password.", "error")
            return render_template("login.html", email=email), 400
        wait = lockout.minutes_left(email)
        if wait:
            # Even the right password is refused while locked, and unknown emails get the same message.
            flash(f"Too many failed log-in attempts. Please wait {wait} minute{'s' if wait != 1 else ''} and try again.", "error")
            return render_template("login.html", email=email), 429
        user = db.query("SELECT * FROM users WHERE lower(email)=?", (email,), one=True)
        good = check_password_hash(user["password_hash"] if user else _DUMMY_HASH, password)
        if user and user["status"] == "active" and good:
            lockout.clear(email)
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("main.index"))
        if user and good and user["status"] == "deactivated":
            flash("This account has been deactivated. Ask your manager or an admin to reactivate it.", "error")
            return render_template("login.html", email=email), 403
        if lockout.record_failure(email):
            flash(f"Too many failed log-in attempts. This email is blocked for {lockout.LOCK_MINUTES} minutes.", "error")
            return render_template("login.html", email=email), 429
        flash("Incorrect email or password.", "error")
        return render_template("login.html", email=email)
    return render_template("login.html")


NEUTRAL_RESET_MESSAGE = (
    "If that email belongs to an active account, a reset link is on its way. "
    "It works once and expires in 1 hour. You can ask for up to 3 links per hour."
)


@bp.route("/forgot", methods=["GET", "POST"])
def forgot_password():
    """Always answers the same way, so the page never reveals which emails have accounts."""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()[:254]
        if mailer.is_valid_email(email) and not resets.too_many_requests(email):
            resets.record_request(email)
            user = db.query("SELECT * FROM users WHERE lower(email)=? AND status='active'", (email,), one=True)
            if user:
                token = resets.create(user["id"])
                link = url_for("auth.reset_password", token=token, _external=True)
                mailer.send_email(
                    user["email"], "Reset your Sprintly password",
                    f"Hi {user['name']},\n\nSomeone asked to reset the password for this account. Open this link to choose a new one "
                    f"(it works once and expires in {resets.RESET_MINUTES} minutes):\n\n{link}\n\n"
                    "If this was not you, ignore this email and your password stays the same.\n",
                )
        flash(NEUTRAL_RESET_MESSAGE, "success")
        return redirect(url_for("auth.forgot_password"))
    return render_template("forgot.html")


@bp.route("/reset/<token>", methods=["GET", "POST"])
def reset_password(token):
    found = resets.find_valid(token)
    if found is None:
        return render_template("reset.html", invalid=True), 410
    reset_row, user = found
    if request.method == "POST":
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        problem = passwords.error_message(password, user["email"], user["name"])
        if problem:
            flash(problem, "error")
        elif password != confirm:
            flash("The two passwords do not match.", "error")
        else:
            db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(password), user["id"]))
            resets.finish(reset_row)
            lockout.clear(user["email"])          # a locked-out person who resets can log in straight away
            flash("Your password has been changed. You can log in now.", "success")
            return redirect(url_for("auth.login"))
    return render_template("reset.html", invalid=False, person=user)


@bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


@bp.route("/invite/<token>", methods=["GET", "POST"])
def accept_invite(token):
    user = invites.find_pending_user(token)
    if user is None:
        return render_template("invite.html", invalid=True), 410
    if request.method == "POST":
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        problem = passwords.error_message(password, user["email"], user["name"])
        if problem:
            flash(problem, "error")
        elif password != confirm:
            flash("The two passwords do not match.", "error")
        else:
            invites.activate(user["id"], generate_password_hash(password))
            flash("Your password is set. You can log in now.", "success")
            return redirect(url_for("auth.login"))
    return render_template("invite.html", invalid=False, invited=user)


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = current_user()
    if request.method == "POST":
        current = request.form.get("current_password", "")
        new = request.form.get("new_password", "")
        confirm = request.form.get("confirm_password", "")
        if not check_password_hash(user["password_hash"], current):
            flash("Your current password is incorrect.", "error")
        elif passwords.error_message(new, user["email"], user["name"]):
            flash(passwords.error_message(new, user["email"], user["name"]), "error")
        elif new != confirm:
            flash("The new passwords do not match.", "error")
        elif check_password_hash(user["password_hash"], new):
            flash("Choose a password different from your current one.", "error")
        else:
            db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(new), user["id"]))
            flash("Password changed.", "success")
            return redirect(url_for("auth.profile"))
    return render_template("profile.html")


@bp.route("/profile/notifications", methods=["POST"])
@login_required
def profile_notifications():
    on = request.form.get("email_notifications") == "on"        # an unticked box sends nothing at all
    notifications.set_preference(current_user()["id"], on)
    flash("Email notifications are on." if on else "Email notifications are off.", "success")
    return redirect(url_for("auth.profile"))
