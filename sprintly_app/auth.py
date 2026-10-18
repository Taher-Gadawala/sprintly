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
import timeutil


def current_user():
    if "user_id" not in session:
        return None
    if "_user_cache" not in g:
        user = db.query("SELECT * FROM users WHERE id = ?", (session["user_id"],), one=True)
        if user is not None and user["status"] != "active":
            user = None                      # deactivated while logged in: the very next request is logged out
        if user is None:
            session.clear()
        g._user_cache = user
    return g._user_cache


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if user is None:
                return redirect(url_for("auth.login"))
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


def board_edit_override(user, board_id):
    """True / False if a manager set an explicit rule for this person on this board, else None."""
    row = db.query("SELECT can_edit FROM board_permissions WHERE board_id=? AND user_id=?", (board_id, user["id"]), one=True)
    return None if row is None else bool(row["can_edit"])


def can_create_task(user, board):
    if can_manage_group(user, board["group_id"]):
        return True                                   # managers/admins can never be locked out
    override = board_edit_override(user, board["id"])
    return True if override is None else override     # "view only" blocks creating too


def can_edit_task(user, task, sprint=None):
    """Edit or delete a task.
    Order matters: managers/admins always; then an explicit per-board rule wins
    (either way); only if there is none do the default rules apply."""
    if user["role"] == "admin":
        return True
    board = db.query("SELECT * FROM boards WHERE id = ?", (task["board_id"],), one=True)
    if board and can_manage_group(user, board["group_id"]):
        return True
    override = board_edit_override(user, task["board_id"])
    if override is not None:
        return override
    if task["created_by"] == user["id"]:
        return True
    return sprint is not None and sprint["scrum_master_id"] == user["id"]


def can_run_sprint(user, sprint, board):
    """Plan, start or complete a sprint: that sprint's Scrum Master, or a
    manager/admin of the board's group. Plain members get a 403."""
    if user["role"] == "admin":
        return True
    if sprint["scrum_master_id"] and sprint["scrum_master_id"] == user["id"]:
        return True
    return can_manage_group(user, board["group_id"])


def is_assignee(user, task):
    return task["assignee_id"] is not None and task["assignee_id"] == user["id"]


def can_change_status(user, task, board):
    """Start / complete / reopen a task: only its assignee, or a manager/admin
    of the board's group (an override that gets written to the history log).
    An unassigned task can therefore only be moved by a manager."""
    return is_assignee(user, task) or can_manage_group(user, board["group_id"])


# ---------------------------------------------------------------------
# Fetch-and-authorize helpers. Every route was re-writing "look this row
# up, 404 if missing, 403 if not permitted" by hand; centralizing it here
# means each route gets a permitted, guaranteed-to-exist row in one line.
# ---------------------------------------------------------------------

def get_group_or_404(group_id):
    group = db.query("SELECT * FROM groups_ WHERE id = ?", (group_id,), one=True)
    if group is None:
        abort(404)
    return group


def get_board_or_404(board_id, user=None, require_manage=False):
    user = user or current_user()
    board = db.query("SELECT * FROM boards WHERE id = ? AND deleted_at IS NULL", (board_id,), one=True)
    if board is None:
        abort(404)
    if require_manage:
        if not can_manage_group(user, board["group_id"]):
            abort(403)
    elif not can_view_group(user, board["group_id"]):
        abort(403)
    return board


def get_sprint_or_404(sprint_id, user=None):
    user = user or current_user()
    sprint = db.query("SELECT * FROM sprints WHERE id = ?", (sprint_id,), one=True)
    if sprint is None:
        abort(404)
    board = get_board_or_404(sprint["board_id"], user=user)
    return sprint, board


def get_task_or_404(task_id, user=None):
    user = user or current_user()
    task = db.query("SELECT * FROM tasks WHERE id = ?", (task_id,), one=True)
    if task is None:
        abort(404)
    board = get_board_or_404(task["board_id"], user=user)
    return task, board


# ---------------------------------------------------------------------
# Sidebar navigation + dashboard stats, scoped by role. Pulling this out
# of the view functions is what lets the same base template render a
# genuinely different nav per role instead of hiding/showing buttons.
# ---------------------------------------------------------------------

def visible_group_ids(user):
    if user["role"] == "admin":
        return [r["id"] for r in db.query("SELECT id FROM groups_")]
    if user["role"] == "manager":
        return managed_group_ids(user)
    return [user["group_id"]] if user["group_id"] else []


def sidebar_nav(user):
    """List of {group, boards} the current role should see in the sidebar."""
    if user is None:
        return []
    gids = visible_group_ids(user)
    if not gids:
        return []
    placeholders = ",".join("?" * len(gids))
    groups = db.query(f"SELECT * FROM groups_ WHERE id IN ({placeholders}) ORDER BY name", gids)
    nav = []
    for g in groups:
        boards = db.query(
            "SELECT id, name, tag FROM boards WHERE group_id=? AND deleted_at IS NULL ORDER BY created_at DESC",
            (g["id"],),
        )
        nav.append({"group": g, "boards": boards})
    return nav


def workspace_stats(user):
    """Aggregate counts for the admin/manager overview dashboard."""
    gids = visible_group_ids(user)
    if not gids:
        return {"groups": 0, "boards": 0, "active_sprints": 0, "overdue_tasks": 0}
    placeholders = ",".join("?" * len(gids))
    boards = db.query(f"SELECT id FROM boards WHERE group_id IN ({placeholders}) AND deleted_at IS NULL", gids)
    board_ids = [b["id"] for b in boards]
    active_sprints, overdue = 0, 0
    if board_ids:
        bp = ",".join("?" * len(board_ids))
        active_sprints = len(db.query(
            f"SELECT id FROM sprints WHERE board_id IN ({bp}) AND status='active'", board_ids
        ))
        overdue = len(db.query(
            f"""SELECT id FROM tasks WHERE board_id IN ({bp}) AND deleted_at IS NULL
                AND stage != 'completed' AND expected_delivery_date IS NOT NULL
                AND expected_delivery_date < ?""",
            board_ids + [timeutil.today_kl().isoformat()],     # KL calendar day, not UTC date('now')
        ))
    return {"groups": len(gids), "boards": len(board_ids), "active_sprints": active_sprints, "overdue_tasks": overdue}


def my_tasks(user):
    """Tasks assigned to this user across their group, for the employee 'My Tasks' view."""
    if not user["group_id"]:
        return []
    return db.query(
        """SELECT t.*, b.name as board_name, b.id as board_id,
                  s.name as sprint_name, s.status as sprint_status, s.id as sprint_id_confirmed
           FROM tasks t
           JOIN boards b ON b.id = t.board_id
           LEFT JOIN sprints s ON s.id = t.sprint_id
           WHERE b.group_id = ? AND t.assignee_id = ? AND t.deleted_at IS NULL
           ORDER BY CASE t.priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END""",
        (user["group_id"], user["id"]),
    )
