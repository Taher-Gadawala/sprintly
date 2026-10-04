"""FS2101-171: users get a status and a one-time invite token (stored hashed)."""


def upgrade(conn):
    cols = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
    if "status" not in cols:
        # existing accounts stay usable ('active'); new invites start as 'pending'
        conn.execute("ALTER TABLE users ADD COLUMN status TEXT NOT NULL DEFAULT 'active'")
    if "invite_token_hash" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN invite_token_hash TEXT")
        conn.execute("ALTER TABLE users ADD COLUMN invite_expires_at TEXT")
