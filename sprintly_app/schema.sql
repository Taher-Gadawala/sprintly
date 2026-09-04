-- Users: admin (global), manager (scoped to groups they manage), member (belongs to one group)
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('admin', 'manager', 'member')),
    group_id INTEGER,                       -- set only for 'member' role
    created_at TEXT DEFAULT (datetime('now'))
);

-- Groups: employees are placed in a group; each group's boards are private to it
CREATE TABLE IF NOT EXISTS groups_ (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now'))
);

-- A group can have more than one manager overseeing it
CREATE TABLE IF NOT EXISTS group_managers (
    group_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    PRIMARY KEY (group_id, user_id)
);

CREATE TABLE IF NOT EXISTS boards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    tag TEXT,
    created_by INTEGER,
    created_at TEXT DEFAULT (datetime('now')),
    deleted_at TEXT                          -- soft delete; kept for the history log
);

CREATE TABLE IF NOT EXISTS sprints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    board_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    scrum_master_id INTEGER,
    product_owner_email TEXT,
    status TEXT NOT NULL DEFAULT 'planning' CHECK(status IN ('planning', 'active', 'completed')),
    start_date TEXT,
    end_date TEXT,                           -- target end date, set during planning
    planned_hours REAL DEFAULT 0,            -- snapshot taken when sprint is started
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sprint_members (
    sprint_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    PRIMARY KEY (sprint_id, user_id)
);

-- Tasks live on a board. sprint_id NULL = still sitting in the product backlog.
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    board_id INTEGER NOT NULL,
    sprint_id INTEGER,
    title TEXT NOT NULL,
    description TEXT,
    priority TEXT NOT NULL DEFAULT 'medium' CHECK(priority IN ('low', 'medium', 'high', 'urgent')),
    stage TEXT NOT NULL DEFAULT 'in_progress' CHECK(stage IN ('in_progress', 'completed')),
    tag TEXT,
    assignee_id INTEGER,
    expected_hours REAL DEFAULT 0,
    expected_delivery_date TEXT,
    created_by INTEGER,
    created_at TEXT DEFAULT (datetime('now')),
    deleted_at TEXT
);

CREATE TABLE IF NOT EXISTS time_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    hours REAL NOT NULL,
    log_date TEXT NOT NULL DEFAULT (date('now')),
    note TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- Every create/edit/delete across the app writes a row here
CREATE TABLE IF NOT EXISTS history_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL,
    entity_id INTEGER,
    entity_name TEXT,
    action TEXT NOT NULL,                    -- created / updated / deleted / started / completed
    user_id INTEGER,
    group_id INTEGER,
    timestamp TEXT DEFAULT (datetime('now'))
);
