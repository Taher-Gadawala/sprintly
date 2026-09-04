"""
Small wrapper around sqlite3. No ORM is used here on purpose -- for a
prototype this size, plain SQL is easier to read and modify than learning
an ORM's API on top of everything else.
"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "instance", "scrumboard.db")
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "schema.sql")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row       # lets us access columns by name, e.g. row["title"]
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_db()
    with open(SCHEMA_PATH) as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()


def query(sql, params=(), one=False):
    conn = get_db()
    cur = conn.execute(sql, params)
    rows = cur.fetchall()
    conn.close()
    return (rows[0] if rows else None) if one else rows


def execute(sql, params=()):
    """For INSERT/UPDATE/DELETE. Returns the new row id (for INSERTs)."""
    conn = get_db()
    cur = conn.execute(sql, params)
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def log_history(entity_type, entity_id, entity_name, action, user_id, group_id=None):
    execute(
        """INSERT INTO history_log (entity_type, entity_id, entity_name, action, user_id, group_id)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (entity_type, entity_id, entity_name, action, user_id, group_id),
    )
