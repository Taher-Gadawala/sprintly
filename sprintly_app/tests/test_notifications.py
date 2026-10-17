"""FS2101-50: email notifications, tested with a fake mail server (nothing is really sent)."""
import pytest

import database as db
import mailer
import notifications
from tests.conftest import PASSWORD


@pytest.fixture
def outbox(monkeypatch):
    box = []
    monkeypatch.setattr(mailer, "send_email", lambda to, subject, body: box.append((to, subject, body)) or True)
    return box


def _to(box, email):
    return [m for m in box if m[0] == email]


def _create(client, world, **data):
    return client.post(f"/boards/{world['board']}/tasks", data={"title": "Write the guide", **data})


# ---- assignment ----

def test_assigning_a_task_to_someone_else_emails_them(world, login, outbox):
    _create(login("manager@demo.com"), world, assignee_id=str(world["m1"]), expected_hours="3", priority="high")
    assert len(outbox) == 1
    to, subject, body = outbox[0]
    assert to == "member1@demo.com"
    assert subject == "Mona Manager assigned you: Write the guide"
    assert "Hi Sam Developer" in body and "Priority: high" in body and "Estimate: 3 h" in body
    assert "http://localhost/tasks/" in body                       # a full link, not a relative one


def test_the_link_in_the_email_opens_the_task(world, login, outbox):
    client = login("manager@demo.com")
    _create(client, world, assignee_id=str(world["m1"]))
    path = outbox[0][2].split("http://localhost")[1].split()[0]
    assert client.get(path).status_code == 200


def test_assigning_a_task_to_yourself_sends_nothing(world, login, outbox):
    _create(login("member1@demo.com"), world, assignee_id=str(world["m1"]))
    assert outbox == []


def test_an_unassigned_task_sends_nothing(world, login, outbox):
    _create(login("manager@demo.com"), world)
    assert outbox == []


def test_changing_the_assignee_in_an_edit_emails_only_the_new_person(world, login, make_task, outbox):
    t = make_task("Edit me", assignee=world["m1"])
    client = login("manager@demo.com")
    client.post(f"/tasks/{t}/edit", data={"title": "Edit me", "assignee_id": str(world["m2"])})
    assert [m[0] for m in outbox] == ["member2@demo.com"]


def test_an_edit_that_keeps_the_assignee_sends_nothing(world, login, make_task, outbox):
    t = make_task("Edit me", assignee=world["m1"])
    login("manager@demo.com").post(f"/tasks/{t}/edit", data={"title": "New title", "assignee_id": str(world["m1"])})
    assert outbox == []


def test_unassigning_sends_nothing(world, login, make_task, outbox):
    t = make_task("Edit me", assignee=world["m1"])
    login("manager@demo.com").post(f"/tasks/{t}/edit", data={"title": "Edit me", "assignee_id": ""})
    assert outbox == []


# ---- the switch ----

def test_everyone_starts_with_emails_on(world):
    assert db.query("SELECT email_notifications FROM users WHERE id=?", (world["m1"],), one=True)["email_notifications"] == 1


def test_profile_page_shows_the_switch_and_its_state(world, login):
    page = login("member1@demo.com").get("/profile").get_data(as_text=True)
    assert 'name="email_notifications"' in page and "checked" in page


def test_switching_off_stops_the_emails_and_the_page_remembers_it(world, login, outbox):
    me = login("member1@demo.com")
    me.post("/profile/notifications", data={})                         # an unticked box sends nothing
    assert db.query("SELECT email_notifications FROM users WHERE id=?", (world["m1"],), one=True)["email_notifications"] == 0
    assert "checked" not in me.get("/profile").get_data(as_text=True).split("Email notifications")[1]
    _create(login("manager@demo.com"), world, assignee_id=str(world["m1"]))
    assert outbox == []


def test_switching_back_on_resumes_the_emails(world, login, outbox):
    me = login("member1@demo.com")
    me.post("/profile/notifications", data={})
    me.post("/profile/notifications", data={"email_notifications": "on"})
    _create(login("manager@demo.com"), world, assignee_id=str(world["m1"]))
    assert len(outbox) == 1


def test_switching_off_only_affects_that_person(world, login, outbox):
    login("member1@demo.com").post("/profile/notifications", data={})
    _create(login("manager@demo.com"), world, assignee_id=str(world["m2"]))
    assert [m[0] for m in outbox] == ["member2@demo.com"]


def test_the_switch_needs_a_login(world, app):
    assert app.test_client().post("/profile/notifications", data={}).status_code == 302


def test_deactivated_and_pending_accounts_are_never_emailed(world, outbox):
    db.execute("UPDATE users SET status='pending' WHERE id=?", (world["m1"],))
    assert notifications.message_for(world["m1"], "s", "b") == []
    db.execute("UPDATE users SET status='deactivated' WHERE id=?", (world["m1"],))
    assert notifications.message_for(world["m1"], "s", "b") == []


def test_every_email_says_how_to_switch_them_off(world, login, outbox):
    _create(login("manager@demo.com"), world, assignee_id=str(world["m1"]))
    assert "switch these emails off on your Profile page" in outbox[0][2]


# ---- sprint start ----

def _planned(world, make_sprint, make_task, sm=None):
    sid = make_sprint(status="planning", scrum_master=sm or world["m3"])
    make_task("Alpha", assignee=world["m1"], sprint_id=sid)
    make_task("Beta", assignee=world["m1"], sprint_id=sid)
    make_task("Gamma", assignee=world["m2"], sprint_id=sid)
    return sid


def test_starting_a_sprint_emails_each_member_with_their_own_tasks(world, login, make_sprint, make_task, outbox):
    sid = _planned(world, make_sprint, make_task)
    login("manager@demo.com").post(f"/sprints/{sid}/start")
    assert {m[0] for m in outbox} == {"member1@demo.com", "member2@demo.com", "member3@demo.com"}
    sam = _to(outbox, "member1@demo.com")[0]
    assert sam[1] == "Sprint 1 has started"
    assert "Your tasks (2)" in sam[2] and "Alpha" in sam[2] and "Beta" in sam[2] and "Gamma" not in sam[2]
    assert "Target end date:" in sam[2]
    assert "Scrum Master" in _to(outbox, "member3@demo.com")[0][2]            # no tasks, but the Scrum Master


def test_the_person_who_starts_the_sprint_is_not_emailed(world, login, make_sprint, make_task, outbox):
    sid = _planned(world, make_sprint, make_task)
    login("member3@demo.com").post(f"/sprints/{sid}/start")                    # the Scrum Master starts it
    assert "member3@demo.com" not in {m[0] for m in outbox}
    assert len(outbox) == 2


def test_people_with_emails_off_are_skipped_at_sprint_start(world, login, make_sprint, make_task, outbox):
    sid = _planned(world, make_sprint, make_task)
    notifications.set_preference(world["m2"], False)
    login("manager@demo.com").post(f"/sprints/{sid}/start")
    assert "member2@demo.com" not in {m[0] for m in outbox}


def test_a_start_that_is_refused_sends_nothing(world, login, make_sprint, outbox):
    sid = make_sprint(status="planning", scrum_master=world["m1"])             # no tasks: refused
    login("manager@demo.com").post(f"/sprints/{sid}/start")
    assert outbox == []


def test_a_long_task_list_is_shortened(world, login, make_sprint, make_task, outbox):
    sid = make_sprint(status="planning", scrum_master=world["m2"])
    for i in range(13):
        make_task(f"Task {i:02d}", assignee=world["m1"], sprint_id=sid)
    login("manager@demo.com").post(f"/sprints/{sid}/start")
    assert "...and 3 more" in _to(outbox, "member1@demo.com")[0][2]


# ---- sprint end ----

def _running(world, make_sprint, make_task):
    sid = make_sprint(status="active", scrum_master=world["m3"])
    make_task("Done", assignee=world["m1"], sprint_id=sid, stage="completed")
    make_task("Late A", assignee=world["m2"], sprint_id=sid, stage="in_progress")
    make_task("Late B", assignee=world["m2"], sprint_id=sid, stage="todo")
    make_task("Nobody's", sprint_id=sid, stage="todo")
    return sid


def test_ending_a_sprint_emails_only_people_with_unfinished_tasks(world, login, make_sprint, make_task, outbox):
    sid = _running(world, make_sprint, make_task)
    login("manager@demo.com").post(f"/sprints/{sid}/complete", data={"carry": "backlog"})
    assert [m[0] for m in outbox] == ["member2@demo.com"]
    to, subject, body = outbox[0]
    assert subject == "Sprint 1 ended with unfinished tasks"
    assert "2 of your tasks were not finished and moved to the backlog" in body
    assert "Late A" in body and "Late B" in body and "Done" not in body


def test_the_email_names_the_next_sprint_when_tasks_move_there(world, login, make_sprint, make_task, outbox):
    sid = _running(world, make_sprint, make_task)
    make_sprint(status="planning", name="Sprint 2", scrum_master=world["m3"])
    login("manager@demo.com").post(f"/sprints/{sid}/complete", data={"carry": "next"})
    assert "moved to sprint Sprint 2" in outbox[0][2]


def test_one_unfinished_task_reads_correctly(world, login, make_sprint, make_task, outbox):
    sid = make_sprint(status="active", scrum_master=world["m3"])
    make_task("Only one", assignee=world["m1"], sprint_id=sid, stage="todo")
    login("manager@demo.com").post(f"/sprints/{sid}/complete", data={"carry": "backlog"})
    assert "1 of your task was not finished" in outbox[0][2]


def test_a_sprint_that_finishes_everything_sends_nothing(world, login, make_sprint, make_task, outbox):
    sid = make_sprint(status="active", scrum_master=world["m3"])
    make_task("All done", assignee=world["m1"], sprint_id=sid, stage="completed")
    login("manager@demo.com").post(f"/sprints/{sid}/complete", data={"carry": "backlog"})
    assert outbox == []


def test_the_person_ending_the_sprint_is_not_emailed_about_their_own_tasks(world, login, make_sprint, make_task, outbox):
    sid = make_sprint(status="active", scrum_master=world["m2"])
    make_task("Mine", assignee=world["m2"], sprint_id=sid, stage="todo")
    login("member2@demo.com").post(f"/sprints/{sid}/complete", data={"carry": "backlog"})      # Scrum Master ends it
    assert outbox == []


def test_emails_off_is_respected_when_a_sprint_ends(world, login, make_sprint, make_task, outbox):
    sid = _running(world, make_sprint, make_task)
    notifications.set_preference(world["m2"], False)
    login("manager@demo.com").post(f"/sprints/{sid}/complete", data={"carry": "backlog"})
    assert outbox == []


# ---- failures never break the page ----

def test_a_mail_server_error_does_not_break_assigning(world, login, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("mail server down")
    monkeypatch.setattr(mailer, "send_email", boom)
    resp = _create(login("manager@demo.com"), world, assignee_id=str(world["m1"]))
    assert resp.status_code == 302
    assert db.query("SELECT COUNT(*) n FROM tasks WHERE title='Write the guide'", one=True)["n"] == 1


def test_one_failing_address_does_not_stop_the_others(world, login, make_sprint, make_task, monkeypatch):
    sent = []
    def flaky(to, subject, body):
        if to == "member1@demo.com":
            raise RuntimeError("bad address")
        sent.append(to)
        return True
    monkeypatch.setattr(mailer, "send_email", flaky)
    sid = _planned(world, make_sprint, make_task)
    assert login("manager@demo.com").post(f"/sprints/{sid}/start").status_code == 302
    assert set(sent) == {"member2@demo.com", "member3@demo.com"}


def test_with_no_mail_server_configured_the_actions_still_work(world, login, make_sprint, make_task, monkeypatch):
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.delenv("FLASK_DEBUG", raising=False)
    sid = _planned(world, make_sprint, make_task)
    assert login("manager@demo.com").post(f"/sprints/{sid}/start").status_code == 302
    assert db.query("SELECT status FROM sprints WHERE id=?", (sid,), one=True)["status"] == "active"


def test_outside_tests_mail_is_sent_in_a_background_thread(world, app, monkeypatch):
    """When TESTING is off, dispatch must return at once and deliver from another thread."""
    import threading
    seen = {}
    done = threading.Event()
    def fake(to, subject, body):
        seen["thread"] = threading.current_thread()
        done.set()
        return True
    monkeypatch.setattr(mailer, "send_email", fake)
    app.config["TESTING"] = False
    with app.app_context():
        notifications.dispatch([("a@b.com", "s", "b")])
    assert done.wait(3)
    assert seen["thread"] is not threading.main_thread()
