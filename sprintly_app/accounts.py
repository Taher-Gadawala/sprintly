"""Deactivating and reactivating accounts (FS2101-49).

A deactivated person keeps their name, time logs, completed work and history, so past sprints and
reports stay correct. They simply cannot use the app any more, and nothing new can be given to them.

Deactivating someone:
  * unassigns their OPEN tasks (not completed). Finished tasks keep their name.
  * clears them as Scrum Master of sprints that are still planning or running, so those sprints
    show "Not set" and a manager can choose someone else
  * cancels any invite link or password-reset link they still hold
  * writes one history line for the person and one for every task and sprint it touched
  * re-syncs the member list of every sprint it touched

Reactivating gives access back. Tasks stay unassigned. Someone who never accepted their invite
goes back to 'pending' and gets a fresh invite, instead of an active account nobody can log in to.
"""
import database as db
import invites
import timeutil
from auth import managed_group_ids
import sprint_members

ACTIVE = "active"
PENDING = "pending"
DEACTIVATED = "deactivated"


def can_change(actor, target):
    """(allowed, reason). Reason is a sentence for the person, '' when allowed."""
    if actor["role"] == "member":
        return False, "Only admins and managers can do this."
    if actor["id"] == target["id"]:
        return False, "You can't deactivate your own account."
    if actor["role"] == "manager":
        if target["role"] != "member" or target["group_id"] not in managed_group_ids(actor):
            return False, "Managers can only change members of the groups they manage."
    return True, ""


def open_tasks(user_id):
    """Tasks that deactivating this person would unassign."""
    return db.query(
        """SELECT id, title, sprint_id, board_id FROM tasks
           WHERE assignee_id = ? AND stage != 'completed' AND deleted_at IS NULL ORDER BY id""",
        (user_id,),
    )


def open_task_counts():
    """{user_id: number of open tasks}, for the confirm dialogs on the Team page."""
    return {r["assignee_id"]: r["n"] for r in db.query(
        """SELECT assignee_id, COUNT(*) AS n FROM tasks
           WHERE assignee_id IS NOT NULL AND stage != 'completed' AND deleted_at IS NULL GROUP BY assignee_id"""
    )}


def scrum_master_counts():
    """{user_id: number of planning/active sprints they are Scrum Master of}, for the confirm dialogs."""
    return {r["scrum_master_id"]: r["n"] for r in db.query(
        """SELECT scrum_master_id, COUNT(*) AS n FROM sprints
           WHERE scrum_master_id IS NOT NULL AND status IN ('planning', 'active') GROUP BY scrum_master_id"""
    )}


def scrum_master_sprints(user_id):
    return db.query(
        "SELECT id, name FROM sprints WHERE scrum_master_id = ? AND status IN ('planning', 'active') ORDER BY id",
        (user_id,),
    )


def last_active_admin(target):
    """True when this person is the only active admin, so deactivating them would lock everyone out."""
    if target["role"] != "admin" or target["status"] != ACTIVE:
        return False
    row = db.query("SELECT COUNT(*) AS n FROM users WHERE role='admin' AND status='active' AND id != ?", (target["id"],), one=True)
    return row["n"] == 0


def _history_group(target):
    if target["group_id"]:
        return target["group_id"]
    managed = managed_group_ids(target)
    return managed[0] if managed else None


def deactivate(target, actor):
    """Returns {'tasks': n unassigned, 'sprints': n Scrum Master roles cleared}."""
    now = timeutil.now_utc().strftime("%Y-%m-%d %H:%M:%S")
    tasks = open_tasks(target["id"])
    sprints = scrum_master_sprints(target["id"])
    member_of = db.query(
        """SELECT sm.sprint_id FROM sprint_members sm JOIN sprints s ON s.id = sm.sprint_id
           WHERE sm.user_id = ? AND s.status != 'completed'""", (target["id"],))
    touched_sprints = ({t["sprint_id"] for t in tasks if t["sprint_id"]} | {s["id"] for s in sprints}
                       | {r["sprint_id"] for r in member_of})

    for t in tasks:
        db.execute("UPDATE tasks SET assignee_id = NULL WHERE id = ?", (t["id"],))
        board = db.query("SELECT group_id FROM boards WHERE id = ?", (t["board_id"],), one=True)
        db.log_history("task", t["id"], t["title"], f"unassigned because {target['name']} was deactivated",
                       actor["id"], board["group_id"] if board else None)
    for s in sprints:
        db.execute("UPDATE sprints SET scrum_master_id = NULL WHERE id = ?", (s["id"],))
        board = db.query("SELECT b.group_id FROM boards b JOIN sprints s ON s.board_id = b.id WHERE s.id = ?", (s["id"],), one=True)
        db.log_history("sprint", s["id"], s["name"], f"Scrum Master cleared because {target['name']} was deactivated",
                       actor["id"], board["group_id"] if board else None)

    db.execute(
        "UPDATE users SET status = ?, deactivated_at = ?, invite_token_hash = NULL, invite_expires_at = NULL WHERE id = ?",
        (DEACTIVATED, now, target["id"]),
    )
    db.execute("UPDATE password_resets SET used_at = ? WHERE user_id = ? AND used_at IS NULL", (now, target["id"]))
    db.log_history("user", target["id"], target["name"], "deactivated", actor["id"], _history_group(target))
    for sid in touched_sprints:
        sprint_members.sync(sid)
    return {"tasks": len(tasks), "sprints": len(sprints)}


def reactivate(target, actor):
    """Returns the new status: 'active', or 'pending' when they never set a password (a new invite is needed)."""
    never_set_password = target["password_hash"] == invites.UNUSABLE_PASSWORD
    status = PENDING if never_set_password else ACTIVE
    db.execute("UPDATE users SET status = ?, deactivated_at = NULL WHERE id = ?", (status, target["id"]))
    db.log_history("user", target["id"], target["name"], "reactivated", actor["id"], _history_group(target))
    return status
