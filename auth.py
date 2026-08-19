"""
Session-based auth (no third-party login library, to keep dependencies
minimal) plus the permission rules described in the product backlog:

- admin        sees and manages everything
- manager      sees and manages only the group(s) they're assigned to
- member       sees only their own group, and can only edit tasks/boards
               they created (unless they're also a manager/admin of that group)
"""
from functools import wraps
from flask import session, redirect, url_for, abort, g
import database as db


def current_user():
    if "user_id" not in session:
        return None
    if "_user_cache" not in g:
        g._user_cache = db.query("SELECT * FROM users WHERE id = ?", (session["user_id"],), one=True)
    return g._user_cache


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if user is None:
                return redirect(url_for("login"))
            if user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def managed_group_ids(user):
    """Group IDs a manager oversees. Empty list for non-managers."""
    if user["role"] != "manager":
        return []
    rows = db.query("SELECT group_id FROM group_managers WHERE user_id = ?", (user["id"],))
    return [r["group_id"] for r in rows]


def can_view_group(user, group_id):
    if user["role"] == "admin":
        return True
    if user["role"] == "manager":
        return group_id in managed_group_ids(user)
    return user["group_id"] == group_id


def can_manage_group(user, group_id):
    """Governs deleting boards and purging history -- admin/manager only."""
    if user["role"] == "admin":
        return True
    if user["role"] == "manager":
        return group_id in managed_group_ids(user)
    return False


def can_edit_task(user, task, sprint=None):
    if user["role"] == "admin":
        return True
    if task["created_by"] == user["id"]:
        return True
    if sprint is not None and sprint["scrum_master_id"] == user["id"]:
        return True
    # Fall back to whether they manage the board's group
    board = db.query("SELECT * FROM boards WHERE id = ?", (task["board_id"],), one=True)
    if board:
        return can_manage_group(user, board["group_id"])
    return False
