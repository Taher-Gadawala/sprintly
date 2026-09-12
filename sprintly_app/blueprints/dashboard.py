"""
The dashboard is the clearest place the three roles' interfaces diverge:
admins and managers land on a workspace overview (stats + their groups),
while members land on a personal "My Tasks" view instead of a group
browser -- they only ever have one group, so a groups grid would just be
a single link away from what they actually came here to do.
"""
from flask import Blueprint, render_template, redirect, url_for

from auth import login_required, current_user, workspace_stats, my_tasks as my_tasks_query

bp = Blueprint("main", __name__)


@bp.route("/")
@login_required
def index():
    user = current_user()
    if user["role"] == "member":
        return redirect(url_for("main.my_tasks"))
    # sidebar_nav (the groups+boards list) is already available via the
    # global context processor in app.py, so the template reuses it here.
    return render_template("dashboard.html", stats=workspace_stats(user))


@bp.route("/my-tasks")
@login_required
def my_tasks():
    user = current_user()
    tasks = my_tasks_query(user)
    active = [t for t in tasks if t["sprint_id"] is not None and t["sprint_status"] == "active"]
    backlog = [t for t in tasks if t["sprint_id"] is None]
    other = [t for t in tasks if t["sprint_id"] is not None and t["sprint_status"] != "active"]
    return render_template("my_tasks.html", active=active, backlog=backlog, other=other)
