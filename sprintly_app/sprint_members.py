"""Sprint members are automatic (FS2101-352).

A person is on a sprint when ANY of these is true:
  - a task in the sprint is assigned to them,
  - they have logged time in the sprint,
  - they are the sprint's Scrum Master.
Nobody adds or removes members by hand. Call sync() after anything that changes one of the
three facts above. A completed sprint is frozen: its list is its history.
"""
import database as db

DERIVED_SQL = """
    SELECT assignee_id AS user_id FROM tasks
        WHERE sprint_id = :sid AND deleted_at IS NULL AND assignee_id IS NOT NULL
    UNION
    SELECT user_id FROM time_logs WHERE sprint_id = :sid
    UNION
    SELECT scrum_master_id FROM sprints WHERE id = :sid AND scrum_master_id IS NOT NULL
"""


def derived_members(sprint_id):
    with db.connection() as conn:
        return {r[0] for r in conn.execute(DERIVED_SQL, {"sid": sprint_id})}


def sync(sprint_id):
    """Make sprint_members match the three rules. Safe to call as often as you like."""
    if not sprint_id:
        return
    sprint = db.query("SELECT status FROM sprints WHERE id=?", (sprint_id,), one=True)
    if sprint is None or sprint["status"] == "completed":
        return
    wanted = derived_members(sprint_id)
    with db.connection() as conn:
        have = {r[0] for r in conn.execute("SELECT user_id FROM sprint_members WHERE sprint_id=?", (sprint_id,))}
        for uid in have - wanted:
            conn.execute("DELETE FROM sprint_members WHERE sprint_id=? AND user_id=?", (sprint_id, uid))
        for uid in wanted - have:
            conn.execute("INSERT OR IGNORE INTO sprint_members (sprint_id, user_id) VALUES (?, ?)", (sprint_id, uid))
