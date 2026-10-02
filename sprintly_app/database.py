"""
Small wrapper around sqlite3. No ORM on purpose -- plain SQL is easier to
read for a prototype this size.

Every query/execute goes through connection(), which ALWAYS closes the
connection (even when the SQL raises). Before this, a failed statement left
a connection open and the next request crashed with "database is locked".
"""
import importlib.util
import os
import sqlite3
from contextlib import contextmanager

BASE_DIR = os.path.dirname(__file__)
# Tests point this at a temp file by monkeypatching database.DB_PATH.
DB_PATH = os.environ.get("SPRINTLY_DB") or os.path.join(BASE_DIR, "instance", "scrumboard.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")
MIGRATIONS_DIR = os.path.join(BASE_DIR, "migrations")


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row       # lets us access columns by name, e.g. row["title"]
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def connection():
    conn = get_db()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def query(sql, params=(), one=False):
    with connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return (rows[0] if rows else None) if one else rows


def execute(sql, params=()):
    """For INSERT/UPDATE/DELETE. Returns the new row id (for INSERTs)."""
    with connection() as conn:
        return conn.execute(sql, params).lastrowid


def log_history(entity_type, entity_id, entity_name, action, user_id, group_id=None):
    execute(
        """INSERT INTO history_log (entity_type, entity_id, entity_name, action, user_id, group_id)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (entity_type, entity_id, entity_name, action, user_id, group_id),
    )


# ---------------------------------------------------------------------
# Schema + migrations
#
# schema.sql is the Sprint 1 baseline. Every later change is a numbered file
# in migrations/ (0002_..., 0003_...) that defines upgrade(conn). The runner
# applies any file it has not applied before and records it in
# schema_migrations, so each teammate's local DB upgrades itself the next
# time the app starts -- and two people adding two different migration files
# never conflict in git.
# ---------------------------------------------------------------------

def run_migrations(conn):
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at TEXT DEFAULT (datetime('now')))"
    )
    conn.commit()
    done = {r[0] for r in conn.execute("SELECT name FROM schema_migrations")}
    if not os.path.isdir(MIGRATIONS_DIR):
        return []
    applied = []
    for fname in sorted(os.listdir(MIGRATIONS_DIR)):
        if not fname.endswith(".py") or fname.startswith("_") or fname in done:
            continue
        spec = importlib.util.spec_from_file_location(fname[:-3], os.path.join(MIGRATIONS_DIR, fname))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        conn.isolation_level = None          # we control BEGIN/COMMIT ourselves
        conn.execute("BEGIN")
        try:
            module.upgrade(conn)
            conn.execute("INSERT INTO schema_migrations (name) VALUES (?)", (fname,))
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.isolation_level = ""
        applied.append(fname)
    return applied


def init_db():
    """Safe to call on every start: creates missing tables, then migrates."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_db()
    try:
        with open(SCHEMA_PATH) as f:
            conn.executescript(f.read())
        conn.commit()
        run_migrations(conn)
    finally:
        conn.close()
