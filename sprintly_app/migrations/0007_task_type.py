"""FS2101-377: every task gets a Type: bug, task, feature or us (user story).

Not to be confused with tasks.tag, which is the BOARD's tag shown on cards (e.g. WEB-104).
The default is 'task', so every existing task becomes a Task and nothing else changes.
"""


def upgrade(conn):
    cols = {row[1] for row in conn.execute("PRAGMA table_info(tasks)")}
    if "type" not in cols:
        conn.execute(
            "ALTER TABLE tasks ADD COLUMN type TEXT NOT NULL DEFAULT 'task' CHECK(type IN ('bug', 'task', 'feature', 'us'))"
        )
