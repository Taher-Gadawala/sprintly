"""FS2101-344: remember which stage each unfinished task was in when its sprint completed.

Before this, carried-over tasks were reset to 'todo' and the report could not say whether
they had been in progress or in review. Old rows stay NULL and the report shows "not recorded".
"""


def upgrade(conn):
    cols = {row[1] for row in conn.execute("PRAGMA table_info(sprint_carryover)")}
    if "stage_at_completion" not in cols:
        conn.execute("ALTER TABLE sprint_carryover ADD COLUMN stage_at_completion TEXT")
