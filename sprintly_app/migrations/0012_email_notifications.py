"""FS2101-371: each person can switch email notifications on or off. Everyone starts with them ON."""


def upgrade(conn):
    cols = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
    if "email_notifications" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN email_notifications INTEGER NOT NULL DEFAULT 1")
