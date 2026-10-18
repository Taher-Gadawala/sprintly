"""FS2101-304: accounts can be deactivated and reactivated.

users.status already exists ('pending' or 'active'); 'deactivated' is a third value, so no table
rebuild is needed. This adds WHEN it happened, shown on the Team page."""


def upgrade(conn):
    cols = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
    if "deactivated_at" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN deactivated_at TEXT")
