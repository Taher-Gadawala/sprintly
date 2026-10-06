# Migrations

One file per schema change, named `NNNN_short_name.py`, each with:

```python
def upgrade(conn):
    conn.execute("ALTER TABLE ... ")
```

- Runs automatically on app start (see `database.run_migrations`).
- Applied files are remembered in the `schema_migrations` table.
- Never edit a migration that has been merged; add a new one.
- Take the next free number and check `git pull` first. Two different files
  with different numbers never conflict.
