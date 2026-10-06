"""FS2101-169: whole-feature tests -- a full sprint through the real routes, and CSRF on EVERY POST route."""
import database as db
import stats
from tests.conftest import future, sprint_row, task_row


def test_a_whole_sprint_from_planning_to_report(world, login):
    manager, sam, priya = login("manager@demo.com"), login("member1@demo.com"), login("member2@demo.com")
    board = world["board"]

    # manager plans the sprint
    manager.post(f"/boards/{board}/sprints", data={"name": "Sprint 2", "scrum_master_id": str(world["m1"]), "end_date": future(10)})
    sprint = db.query("SELECT id FROM sprints WHERE name='Sprint 2'", one=True)["id"]
    for title, who, hours in (("Login page", "m1", 4), ("Charts", "m2", 6), ("Docs", "m2", 2)):
        manager.post(f"/boards/{board}/tasks", data={"title": title, "expected_hours": str(hours), "assignee_id": str(world[who])})
        tid = db.query("SELECT id FROM tasks WHERE title=?", (title,), one=True)["id"]
        manager.post(f"/tasks/{tid}/assign_sprint", data={"sprint_id": str(sprint)})
    ids = {r["title"]: r["id"] for r in db.query("SELECT id, title FROM tasks")}

    # Scrum Master (a plain member) starts it
    assert sam.post(f"/sprints/{sprint}/start").status_code == 302
    assert sprint_row(sprint)["status"] == "active"

    # work happens: only assignees move and log
    assert priya.post(f"/tasks/{ids['Login page']}/move", data={"to": "in_progress"}).status_code == 403
    sam.post(f"/tasks/{ids['Login page']}/move", data={"to": "in_progress"})
    sam.post(f"/tasks/{ids['Login page']}/log_time", data={"hours": "3"})
    sam.post(f"/tasks/{ids['Login page']}/move", data={"to": "in_review"})
    sam.post(f"/tasks/{ids['Login page']}/move", data={"to": "completed"})
    priya.post(f"/tasks/{ids['Charts']}/move", data={"to": "in_progress"})
    priya.post(f"/tasks/{ids['Charts']}/log_time", data={"hours": "2"})

    # charts agree with the totals
    assert stats.sprint_logged_hours(sprint) == 5
    burn = manager.get(f"/sprints/{sprint}/burndown.json").get_json()
    # remaining work: Login page is completed (0) + Charts has 6h - 2h logged (4) + Docs untouched (2)
    assert burn["planned_hours"] == 12 and burn["actual"][-1]["y"] == 6
    effort = {r["name"]: r["hours"] for r in manager.get(f"/sprints/{sprint}/member_effort.json").get_json()["sprint"]}
    assert effort["Sam Developer"] == 3 and effort["Priya Designer"] == 2

    # Scrum Master completes it; unfinished work goes back to the backlog
    sam.post(f"/sprints/{sprint}/complete")
    assert task_row(ids["Login page"])["sprint_id"] == sprint
    assert task_row(ids["Charts"])["sprint_id"] is None and task_row(ids["Docs"])["sprint_id"] is None

    # report and history reflect what happened
    report = manager.get(f"/sprints/{sprint}/report").get_data(as_text=True)
    assert "Login page" in report and "Charts" in report and "33%" in report
    actions = [r["action"] for r in db.query("SELECT action FROM history_log WHERE entity_type='task' AND entity_id=?", (ids["Login page"],))]
    assert "logged 3h" in actions and "moved from in review to completed" in actions


def test_every_post_route_rejects_requests_without_a_csrf_token(csrf_app):
    client = csrf_app.test_client()
    post_rules = [r for r in csrf_app.url_map.iter_rules() if "POST" in r.methods and r.endpoint != "static"]
    assert len(post_rules) > 20                       # we really are checking the whole app
    for rule in post_rules:
        url = rule.rule
        for arg in rule.arguments:
            url = url.replace(f"<int:{arg}>", "1").replace(f"<{arg}>", "x")
        assert client.post(url).status_code == 400, f"{rule.rule} accepts a POST without a CSRF token"
