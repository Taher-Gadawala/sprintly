"""
Temporary stub so the app runs without Naing's dashboard / Jonathan's sprints.
After login the home page goes straight into the finished Board / Team area.
"""
from flask import Blueprint, redirect, url_for, render_template_string
from auth import login_required, current_user

bp = Blueprint("main", __name__)

STUB_PAGE = """
{% extends "base.html" %}
{% block title %}Coming soon · Sprintly{% endblock %}
{% block content %}
<div class="card" style="margin-top:2rem; max-width:560px">
  <h1 style="margin:0 0 .5rem">This page is not ready yet</h1>
  <p style="color:var(--muted); margin:0 0 1.25rem">
    Dashboard / My Tasks / Sprint reporting belong to Naing &amp; Jonathan and are still being built.
    Use the sidebar to open a <strong>Group</strong> or <strong>Board</strong> to try the finished work.
  </p>
  <a class="btn btn-primary" href="{{ url_for('team.index') }}">Go to Team</a>
</div>
{% endblock %}
"""


@bp.route("/")
@login_required
def index():
    # Prefer landing on an existing board so you can demo Aung's work immediately
    from database import query
    board = query(
        "SELECT id FROM boards WHERE deleted_at IS NULL ORDER BY created_at DESC LIMIT 1",
        one=True,
    )
    if board:
        return redirect(url_for("boards.view_board", board_id=board["id"]))
    return redirect(url_for("team.index"))


@bp.route("/my-tasks")
@login_required
def my_tasks():
    return render_template_string(STUB_PAGE)
