"""
Login/logout only -- this is an internal company tool, so there's no
public self-registration. See blueprints/team.py for how accounts get
created (admin/manager-driven, from inside the app).
"""
from flask import Blueprint, request, render_template, redirect, url_for, flash, session
from werkzeug.security import check_password_hash, generate_password_hash

import database as db
import invites

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = db.query("SELECT * FROM users WHERE lower(email)=?", (email,), one=True)
        if user and user["status"] == "active" and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("main.index"))
        flash("Incorrect email or password.", "error")
    return render_template("login.html")


@bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


MIN_PASSWORD = 8


@bp.route("/invite/<token>", methods=["GET", "POST"])
def accept_invite(token):
    user = invites.find_pending_user(token)
    if user is None:
        return render_template("invite.html", invalid=True), 410
    if request.method == "POST":
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        if len(password) < MIN_PASSWORD:
            flash(f"Password must be at least {MIN_PASSWORD} characters.", "error")
        elif password != confirm:
            flash("The two passwords do not match.", "error")
        else:
            invites.activate(user["id"], generate_password_hash(password))
            flash("Your password is set. You can log in now.", "success")
            return redirect(url_for("auth.login"))
    return render_template("invite.html", invalid=False, invited=user)
