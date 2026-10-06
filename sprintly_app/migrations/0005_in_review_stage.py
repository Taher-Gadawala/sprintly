"""
FS2101-270: add the 'in_review' stage between 'in_progress' and 'completed'.

SQLite cannot change a CHECK constraint in place, so the tasks table is rebuilt
(create tasks_new -> copy every row and column -> drop tasks -> rename).
No task changes stage: existing tasks keep exactly the stage they had.
"""


def upgrade(conn):
    conn.execute("""
        CREATE TABLE tasks_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            board_id INTEGER NOT NULL,
            sprint_id INTEGER,
            title TEXT NOT NULL,
            description TEXT,
            priority TEXT NOT NULL DEFAULT 'medium' CHECK(priority IN ('low', 'medium', 'high', 'urgent')),
            stage TEXT NOT NULL DEFAULT 'todo' CHECK(stage IN ('todo', 'in_progress', 'in_review', 'completed')),
            tag TEXT,
            assignee_id INTEGER,
            expected_hours REAL DEFAULT 0,
            expected_delivery_date TEXT,
            created_by INTEGER,
            created_at TEXT DEFAULT (datetime('now')),
            deleted_at TEXT,
            completed_at TEXT
        )
    """)
    conn.execute("""
        INSERT INTO tasks_new (id, board_id, sprint_id, title, description, priority, stage, tag, assignee_id,
                               expected_hours, expected_delivery_date, created_by, created_at, deleted_at, completed_at)
        SELECT id, board_id, sprint_id, title, description, priority, stage, tag, assignee_id,
               expected_hours, expected_delivery_date, created_by, created_at, deleted_at, completed_at
        FROM tasks
    """)
    conn.execute("DROP TABLE tasks")
    conn.execute("ALTER TABLE tasks_new RENAME TO tasks")
