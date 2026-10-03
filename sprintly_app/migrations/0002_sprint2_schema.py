"""
Sprint 2 schema (FS2101-161). One migration so nobody has to coordinate:

1. tasks   -> new 'todo' stage (default) + completed_at   (needed by 161 UI, 156 burndown)
2. time_logs.sprint_id  -> which sprint the hours were logged in (needed by 157, 158, 159, 162)
3. sprints.started_at / completed_at -> real timestamps instead of date-only (156, 157, 176)
4. sprint_carryover     -> remembers which tasks were carried over from a sprint (159, 162)

SQLite cannot change a CHECK constraint in place, so tasks is rebuilt:
create tasks_new -> copy rows -> drop tasks -> rename.
"""


def _columns(conn, table):
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def upgrade(conn):
    # ---- sprints: real timestamps -------------------------------------
    if "started_at" not in _columns(conn, "sprints"):
        conn.execute("ALTER TABLE sprints ADD COLUMN started_at TEXT")
        conn.execute("ALTER TABLE sprints ADD COLUMN completed_at TEXT")
        conn.execute("UPDATE sprints SET started_at = start_date || ' 00:00:00' WHERE start_date IS NOT NULL")
        conn.execute(
            "UPDATE sprints SET completed_at = end_date || ' 23:59:59' WHERE status = 'completed' AND end_date IS NOT NULL"
        )

    # ---- tasks: rebuild with the To Do stage --------------------------
    conn.execute("""
        CREATE TABLE tasks_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            board_id INTEGER NOT NULL,
            sprint_id INTEGER,
            title TEXT NOT NULL,
            description TEXT,
            priority TEXT NOT NULL DEFAULT 'medium' CHECK(priority IN ('low', 'medium', 'high', 'urgent')),
            stage TEXT NOT NULL DEFAULT 'todo' CHECK(stage IN ('todo', 'in_progress', 'completed')),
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
                               expected_hours, expected_delivery_date, created_by, created_at, deleted_at)
        SELECT id, board_id, sprint_id, title, description, priority, stage, tag, assignee_id,
               expected_hours, expected_delivery_date, created_by, created_at, deleted_at
        FROM tasks
    """)
    conn.execute("DROP TABLE tasks")
    conn.execute("ALTER TABLE tasks_new RENAME TO tasks")

    # Old data: everything defaulted to 'in_progress'. Tasks that are not in a
    # running sprint have not been started, so they become 'todo'.
    conn.execute("""
        UPDATE tasks SET stage = 'todo'
        WHERE stage = 'in_progress'
          AND (sprint_id IS NULL OR sprint_id IN (SELECT id FROM sprints WHERE status = 'planning'))
    """)
    # Already-completed tasks need a completion time for the burndown. Best
    # available guess: their last time log, else the sprint start, else now.
    conn.execute("""
        UPDATE tasks SET completed_at = COALESCE(
            (SELECT MAX(created_at) FROM time_logs WHERE time_logs.task_id = tasks.id),
            (SELECT started_at FROM sprints WHERE sprints.id = tasks.sprint_id),
            datetime('now'))
        WHERE stage = 'completed'
    """)

    # ---- time_logs: remember the sprint the hours belong to -----------
    if "sprint_id" not in _columns(conn, "time_logs"):
        conn.execute("ALTER TABLE time_logs ADD COLUMN sprint_id INTEGER")
        conn.execute("UPDATE time_logs SET sprint_id = (SELECT sprint_id FROM tasks WHERE tasks.id = time_logs.task_id)")

    # ---- carry-over bookkeeping ---------------------------------------
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sprint_carryover (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            from_sprint_id INTEGER NOT NULL,
            to_sprint_id INTEGER,                 -- NULL = went back to the backlog
            carried_at TEXT DEFAULT (datetime('now'))
        )
    """)
