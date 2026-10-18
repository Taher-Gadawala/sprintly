"""History log: task rows show the task's type, and Purge removes only old deletion records."""
from datetime import timedelta

import database as db
import timeutil


def _history_html(login, world, query=""):
    return login("manager@demo.com").get(f"/groups/{world['g1']}/history{query}").get_data(as_text=True)


def _log(world, entity_type, entity_id, name, action, days_ago):
    stamp = (timeutil.now_utc() - timedelta(days=days_ago)).strftime("%Y-%m-%d %H:%M:%S")
    db.execute("""INSERT INTO history_log (entity_type, entity_id, entity_name, action, user_id, group_id, timestamp)
                  VALUES (?, ?, ?, ?, ?, ?, ?)""", (entity_type, entity_id, name, action, world["manager"], world["g1"], stamp))


def _type_cell(html, name):
    row = html.split(f"<td>{name}</td>")[0].rsplit("<tr>", 1)[1]
    return row.split("<td>")[-1].split("</td>")[0].strip()


def test_task_rows_show_the_task_type_instead_of_just_task(world, login, make_task):
    for title, kind in (("Login story", "us"), ("Crash on save", "bug"), ("Dark mode", "feature"), ("Write docs", "task")):
        tid = make_task(title, type=kind)
        _log(world, "task", tid, title, "created", 0)
    html = _history_html(login, world)
    assert _type_cell(html, "Login story") == "Story"
    assert _type_cell(html, "Crash on save") == "Bug"
    assert _type_cell(html, "Dark mode") == "Feature"
    assert _type_cell(html, "Write docs") == "Task"


def test_other_rows_keep_their_entity_name_and_deleted_tasks_keep_their_type(world, login, make_task, make_sprint):
    sid = make_sprint(name="Sprint 9")
    _log(world, "sprint", sid, "Sprint 9", "created", 0)
    tid = make_task("Old story", type="us")
    db.execute("UPDATE tasks SET deleted_at=datetime('now') WHERE id=?", (tid,))
    _log(world, "task", tid, "Old story", "deleted", 0)
    html = _history_html(login, world)
    assert _type_cell(html, "Sprint 9") == "Sprint"
    assert _type_cell(html, "Old story") == "Story"


def test_purge_removes_only_deletion_records_older_than_30_days(world, login, make_task):
    tid = make_task("Gone", type="bug")
    _log(world, "task", tid, "Gone long ago", "deleted", 45)       # old deletion: purged
    _log(world, "task", tid, "Gone recently", "deleted", 5)        # recent deletion: kept for a month
    _log(world, "task", tid, "Created long ago", "created", 60)    # not a deletion: the audit trail stays
    resp = login("manager@demo.com").post(f"/groups/{world['g1']}/history/purge")
    assert resp.status_code == 302
    names = {r["entity_name"] for r in db.query("SELECT entity_name FROM history_log WHERE group_id=?", (world["g1"],))}
    assert "Gone long ago" not in names
    assert {"Gone recently", "Created long ago"} <= names


def test_a_member_cannot_purge(world, login):
    assert login("member1@demo.com").post(f"/groups/{world['g1']}/history/purge").status_code == 403
