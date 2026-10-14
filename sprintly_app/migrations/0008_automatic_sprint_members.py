"""FS2101-354: sprint members are automatic from now on.

Existing sprints get their member list rebuilt with the same three rules the app uses
(a task is assigned to them, they logged time, or they are the Scrum Master).
  - planning and active sprints: the list is REPLACED, so hand-added people with nothing
    to do in the sprint drop off
  - completed sprints: people are only ADDED (never removed), because that list is history
"""

DERIVED = """
    SELECT assignee_id FROM tasks WHERE sprint_id = ? AND deleted_at IS NULL AND assignee_id IS NOT NULL
    UNION
    SELECT user_id FROM time_logs WHERE sprint_id = ?
    UNION
    SELECT scrum_master_id FROM sprints WHERE id = ? AND scrum_master_id IS NOT NULL
"""


def upgrade(conn):
    for sprint_id, status in conn.execute("SELECT id, status FROM sprints").fetchall():
        wanted = {row[0] for row in conn.execute(DERIVED, (sprint_id, sprint_id, sprint_id))}
        if status != "completed":
            conn.execute("DELETE FROM sprint_members WHERE sprint_id = ?", (sprint_id,))
        for user_id in wanted:
            conn.execute("INSERT OR IGNORE INTO sprint_members (sprint_id, user_id) VALUES (?, ?)", (sprint_id, user_id))
