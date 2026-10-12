"""FS2101-171: real emails + invite links instead of typed/default passwords."""
import re

import database as db
import invites
import mailer
from tests.conftest import PASSWORD


def _sent(monkeypatch):
    outbox = []
    monkeypatch.setattr(mailer, "send_email", lambda to, subject, body: outbox.append((to, subject, body)) or True)
    return outbox


def _invite(client, world, email="New.Person@Example.com", name="New Person"):
    return client.post("/team/create", data={"name": name, "email": email, "role": "member", "group_id": str(world["g1"])})


def _token(outbox):
    return re.search(r"/invite/([\w-]+)", outbox[-1][2]).group(1)


def test_add_teammate_form_has_no_password_field(world, login):
    html = login("admin@demo.com").get("/team").get_data(as_text=True)
    assert 'name="password"' not in html
    assert "Send invite" in html


def test_invite_creates_pending_user_and_emails_a_link(world, login, monkeypatch):
    outbox = _sent(monkeypatch)
    _invite(login("manager@demo.com"), world)
    user = db.query("SELECT * FROM users WHERE email='new.person@example.com'", one=True)
    assert user["status"] == "pending"
    assert user["password_hash"] == invites.UNUSABLE_PASSWORD
    assert outbox and outbox[0][0] == "new.person@example.com"
    assert "/invite/" in outbox[0][2]


def test_pending_user_cannot_log_in(world, login, app, monkeypatch):
    _sent(monkeypatch)
    _invite(login("manager@demo.com"), world)
    resp = app.test_client().post("/login", data={"email": "new.person@example.com", "password": "!"})
    assert resp.status_code == 200          # login page again, no redirect


def test_accepting_invite_sets_password_and_activates(world, login, app, monkeypatch):
    outbox = _sent(monkeypatch)
    _invite(login("manager@demo.com"), world)
    token = _token(outbox)
    client = app.test_client()
    assert client.get(f"/invite/{token}").status_code == 200
    resp = client.post(f"/invite/{token}", data={"password": "Orange-Tiger-42!", "confirm": "Orange-Tiger-42!"})
    assert resp.status_code == 302
    assert app.test_client().post("/login", data={"email": "new.person@example.com", "password": "Orange-Tiger-42!"}).status_code == 302


def test_invite_link_works_only_once(world, login, app, monkeypatch):
    outbox = _sent(monkeypatch)
    _invite(login("manager@demo.com"), world)
    token = _token(outbox)
    client = app.test_client()
    client.post(f"/invite/{token}", data={"password": "Orange-Tiger-42!", "confirm": "Orange-Tiger-42!"})
    assert client.get(f"/invite/{token}").status_code == 410


def test_expired_invite_is_rejected(world, login, app, monkeypatch):
    outbox = _sent(monkeypatch)
    _invite(login("manager@demo.com"), world)
    db.execute("UPDATE users SET invite_expires_at='2000-01-01 00:00:00' WHERE email='new.person@example.com'")
    assert app.test_client().get(f"/invite/{_token(outbox)}").status_code == 410


def test_weak_or_mismatched_password_is_rejected(world, login, app, monkeypatch):
    outbox = _sent(monkeypatch)
    _invite(login("manager@demo.com"), world)
    token = _token(outbox)
    client = app.test_client()
    assert client.post(f"/invite/{token}", data={"password": "short", "confirm": "short"}).status_code == 200
    assert client.post(f"/invite/{token}", data={"password": "Longenough1!", "confirm": "Different12!"}).status_code == 200
    assert db.query("SELECT status FROM users WHERE email='new.person@example.com'", one=True)["status"] == "pending"


def test_invite_page_names_the_missing_requirements(world, login, app, monkeypatch):
    outbox = _sent(monkeypatch)
    _invite(login("manager@demo.com"), world)
    page = app.test_client().post(f"/invite/{_token(outbox)}", data={"password": "alllowercase", "confirm": "alllowercase"}).get_data(as_text=True)
    assert "an uppercase letter" in page and "a number" in page


def test_invite_password_cannot_contain_the_persons_name_or_email(world, login, app, monkeypatch):
    outbox = _sent(monkeypatch)
    _invite(login("manager@demo.com"), world)          # New Person <new.person@example.com>
    token = _token(outbox)
    page = app.test_client().post(f"/invite/{token}", data={"password": "Person-Stone-77!", "confirm": "Person-Stone-77!"}).get_data(as_text=True)
    assert "cannot contain your name" in page
    assert db.query("SELECT status FROM users WHERE email='new.person@example.com'", one=True)["status"] == "pending"


def test_duplicate_email_is_rejected_ignoring_case(world, login, monkeypatch):
    _sent(monkeypatch)
    client = login("manager@demo.com")
    _invite(client, world, email="dup@example.com")
    _invite(client, world, email="DUP@EXAMPLE.COM")
    assert len(db.query("SELECT id FROM users WHERE lower(email)='dup@example.com'")) == 1


def test_invalid_email_is_rejected(world, login, monkeypatch):
    _sent(monkeypatch)
    _invite(login("manager@demo.com"), world, email="not-an-email")
    assert db.query("SELECT id FROM users WHERE name='New Person'") == []


def test_manager_cannot_invite_into_another_group(world, login, monkeypatch):
    _sent(monkeypatch)
    resp = login("manager@demo.com").post("/team/create", data={
        "name": "X", "email": "x@example.com", "group_id": str(world["g2"])})
    assert resp.status_code == 403


def test_resend_invalidates_the_old_link(world, login, app, monkeypatch):
    outbox = _sent(monkeypatch)
    client = login("manager@demo.com")
    _invite(client, world)
    old = _token(outbox)
    uid = db.query("SELECT id FROM users WHERE email='new.person@example.com'", one=True)["id"]
    client.post(f"/team/{uid}/resend")
    new = _token(outbox)
    assert new != old
    assert app.test_client().get(f"/invite/{old}").status_code == 410
    assert app.test_client().get(f"/invite/{new}").status_code == 200


def test_create_admin_command(app):
    result = app.test_cli_runner().invoke(
        args=["create-admin", "--name", "Root", "--email", "root@example.com"],
        input="Orange-Tiger-42!\nOrange-Tiger-42!\n")
    assert result.exit_code == 0, result.output
    row = db.query("SELECT role,status FROM users WHERE email='root@example.com'", one=True)
    assert (row["role"], row["status"]) == ("admin", "active")


def test_create_admin_refuses_a_weak_password(app):
    result = app.test_cli_runner().invoke(
        args=["create-admin", "--name", "Root", "--email", "root@example.com"],
        input="adminpass123\nadminpass123\n")
    assert result.exit_code != 0 and "uppercase" in result.output
    assert db.query("SELECT id FROM users WHERE email='root@example.com'") == []


def test_create_admin_refuses_a_password_containing_the_email_name(app):
    result = app.test_cli_runner().invoke(
        args=["create-admin", "--name", "Root", "--email", "rootuser@example.com"],
        input="Rootuser-Fig-77!\nRootuser-Fig-77!\n")
    assert result.exit_code != 0 and "cannot contain" in result.output
