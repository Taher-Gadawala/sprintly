"""FS2101-319: remember failed logins per email so repeated guessing can be blocked.

One row per email address (known or not, so the page behaves the same for both):
    failures      how many wrong passwords in the current window
    window_start  when the current 15-minute window began (UTC)
    locked_until  set once the limit is hit; login is refused until then (UTC)
"""


def upgrade(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS login_attempts (
            email TEXT PRIMARY KEY,
            failures INTEGER NOT NULL DEFAULT 0,
            window_start TEXT NOT NULL,
            locked_until TEXT
        )
    """)
