"""FS2101-177: per-board overrides saying who may create/edit/delete tasks.

One row = an explicit rule for one person on one board:
    can_edit = 1  -> may edit/delete ANY task on this board
    can_edit = 0  -> view only (cannot create, edit or delete tasks)
No row            -> the normal rules (creator, Scrum Master, manager).
"""


def upgrade(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS board_permissions (
            board_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            can_edit INTEGER NOT NULL CHECK(can_edit IN (0, 1)),
            PRIMARY KEY (board_id, user_id)
        )
    """)
