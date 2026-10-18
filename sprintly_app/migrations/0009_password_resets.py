"""FS2101-315: forgot-password links.

password_resets          one row per link we sent. Only a SHA-256 hash of the token is stored,
                         so a leaked database does not leak working links.
password_reset_requests  one row per request for an email, known or not, so the limit
                         (3 per hour) applies to every address and reveals nothing.
"""


def upgrade(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS password_resets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            expires_at TEXT NOT NULL,
            used_at TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS password_reset_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,
            requested_at TEXT NOT NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_reset_requests_email ON password_reset_requests (email, requested_at)")
