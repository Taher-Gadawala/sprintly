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
import passwords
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
        if lockout.record_failure(email):
            flash(f"Too many failed log-in attempts. This email is blocked for {lockout.LOCK_MINUTES} minutes.", "error")
            return render_template("login.html", email=email), 429
        flash("Incorrect email or password.", "error")
        return render_template("login.html", email=email)
    return render_template("login.html")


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
