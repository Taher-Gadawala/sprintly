"""FS2101-318: forgot password / reset link."""
import re
from datetime import timedelta

import pytest

import database as db
import mailer
import resets
import timeutil
from tests.conftest import PASSWORD

GOOD = "Orange-Tiger-42!"


@pytest.fixture
def outbox(monkeypatch):
    sent = []
    monkeypatch.setattr(mailer, "send_email", lambda to, subject, body: sent.append((to, subject, body)) or True)
    return sent


def _ask(app, email="member1@demo.com"):
    return app.test_client().post("/forgot", data={"email": email}, follow_redirects=True)


def _token(outbox):
    return re.search(r"/reset/([\w-]+)", outbox[-1][2]).group(1)


def _can_login(app, email, password):
    return app.test_client().post("/login", data={"email": email, "password": password}).status_code == 302


def test_login_page_links_to_forgot_password(app):
    assert 'href="/forgot"' in app.test_client().get("/login").get_data(as_text=True)


def test_known_active_email_gets_one_email_with_a_link(world, app, outbox):
    page = _ask(app).get_data(as_text=True)
    assert len(outbox) == 1 and outbox[0][0] == "member1@demo.com" and "Reset your Sprintly password" in outbox[0][1]
    assert "/reset/" in outbox[0][2] and "1 hour" in page or "60 minutes" in outbox[0][2]


def test_unknown_email_gets_the_same_message_and_no_email(world, app, outbox):
    known = _ask(app).get_data(as_text=True)
    unknown = _ask(app, "nobody@nowhere.com").get_data(as_text=True)
    assert len(outbox) == 1                                              # only the known address got mail
    pick = lambda html: re.search(r"If that email belongs.*?3 links per hour\.", html, re.S).group(0)
    assert pick(known) == pick(unknown)


def test_garbage_input_gets_the_neutral_message_too(world, app, outbox):
    for bad in ("", "not-an-email", "a" * 400 + "@x.com"):
        assert "If that email belongs" in _ask(app, bad).get_data(as_text=True)
    assert outbox == []


def test_pending_accounts_get_no_email(world, app, outbox):
    db.execute("INSERT INTO users (name,email,password_hash,role,group_id,status) VALUES ('P','p@x.com','!','member',?,'pending')", (world["g1"],))
    _ask(app, "p@x.com")
    assert outbox == []


def test_inactive_accounts_get_no_email(world, app, outbox):
    db.execute("UPDATE users SET status='inactive' WHERE email='member1@demo.com'")
    _ask(app)
    assert outbox == []


def test_email_case_and_spaces_are_ignored(world, app, outbox):
    _ask(app, "  MEMBER1@Demo.com ")
    assert len(outbox) == 1


def test_only_a_hash_of_the_token_is_stored(world, app, outbox):
    _ask(app)
    token = _token(outbox)
    row = db.query("SELECT * FROM password_resets", one=True)
    assert token not in row["token_hash"] and len(row["token_hash"]) == 64 and row["used_at"] is None


def test_the_link_opens_the_reset_page_and_changes_the_password(world, app, outbox):
    _ask(app)
    token = _token(outbox)
    client = app.test_client()
    assert client.get(f"/reset/{token}").status_code == 200
    resp = client.post(f"/reset/{token}", data={"password": GOOD, "confirm": GOOD})
    assert resp.status_code == 302
    assert _can_login(app, "member1@demo.com", GOOD) and not _can_login(app, "member1@demo.com", PASSWORD)


def test_a_link_works_only_once(world, app, outbox):
    _ask(app)
    token = _token(outbox)
    client = app.test_client()
    client.post(f"/reset/{token}", data={"password": GOOD, "confirm": GOOD})
    assert client.get(f"/reset/{token}").status_code == 410
    assert client.post(f"/reset/{token}", data={"password": "Another-Fig-77!", "confirm": "Another-Fig-77!"}).status_code == 410
    assert _can_login(app, "member1@demo.com", GOOD)


def test_a_link_expires_after_one_hour(world, app, outbox, monkeypatch):
    _ask(app)
    token = _token(outbox)
    real = timeutil.now_utc
    monkeypatch.setattr(timeutil, "now_utc", lambda: real() + timedelta(minutes=59))
    assert app.test_client().get(f"/reset/{token}").status_code == 200
    monkeypatch.setattr(timeutil, "now_utc", lambda: real() + timedelta(minutes=61))
    page = app.test_client().get(f"/reset/{token}")
    assert page.status_code == 410 and "expired" in page.get_data(as_text=True)


def test_a_new_request_cancels_the_older_link(world, app, outbox):
    _ask(app)
    old = _token(outbox)
    _ask(app)
    new = _token(outbox)
    assert old != new
    client = app.test_client()
    assert client.get(f"/reset/{old}").status_code == 410 and client.get(f"/reset/{new}").status_code == 200


def test_made_up_tokens_are_rejected(world, app):
    for token in ("nonsense", "a" * 43, "' OR 1=1 --"):
        assert app.test_client().get(f"/reset/{token}").status_code in (404, 410)


def test_weak_mismatched_and_personal_passwords_are_refused_and_the_link_stays_valid(world, app, outbox):
    _ask(app)
    token = _token(outbox)
    client = app.test_client()
    for pw, confirm, needle in [("short", "short", "at least 10"), (GOOD, GOOD + "x", "do not match"),
                                ("Sam-Zebra-7788!", "Sam-Zebra-7788!", "cannot contain"), ("Password123!", "Password123!", "too common")]:
        assert needle in client.post(f"/reset/{token}", data={"password": pw, "confirm": confirm}).get_data(as_text=True)
    assert _can_login(app, "member1@demo.com", PASSWORD)
    assert client.get(f"/reset/{token}").status_code == 200


def test_fourth_request_within_an_hour_is_not_sent_but_looks_the_same(world, app, outbox):
    for _ in range(3):
        _ask(app)
    assert len(outbox) == 3
    page = _ask(app).get_data(as_text=True)
    assert len(outbox) == 3 and "If that email belongs" in page


def test_the_limit_also_applies_to_unknown_addresses_and_lifts_after_an_hour(world, app, outbox, monkeypatch):
    for _ in range(4):
        _ask(app, "ghost@nowhere.com")
    assert resets.too_many_requests("ghost@nowhere.com")
    real = timeutil.now_utc
    monkeypatch.setattr(timeutil, "now_utc", lambda: real() + timedelta(minutes=61))
    assert not resets.too_many_requests("ghost@nowhere.com")
    _ask(app)
    assert len(outbox) == 1


def test_resetting_clears_a_login_lockout(world, app, outbox):
    client = app.test_client()
    for _ in range(5):
        client.post("/login", data={"email": "member1@demo.com", "password": "wrong"})
    assert client.post("/login", data={"email": "member1@demo.com", "password": PASSWORD}).status_code == 429
    _ask(app)
    app.test_client().post(f"/reset/{_token(outbox)}", data={"password": GOOD, "confirm": GOOD})
    assert _can_login(app, "member1@demo.com", GOOD)


def test_a_link_stops_working_if_the_account_becomes_inactive(world, app, outbox):
    _ask(app)
    token = _token(outbox)
    db.execute("UPDATE users SET status='inactive' WHERE email='member1@demo.com'")
    assert app.test_client().get(f"/reset/{token}").status_code == 410


def test_reset_pages_need_the_csrf_token(csrf_app):
    assert csrf_app.test_client().post("/forgot", data={"email": "a@b.com"}).status_code == 400
    assert csrf_app.test_client().post("/reset/abc", data={"password": GOOD, "confirm": GOOD}).status_code in (400, 410)


def test_reset_page_has_the_live_hint(world, app, outbox):
    _ask(app)
    html = app.test_client().get(f"/reset/{_token(outbox)}").get_data(as_text=True)
    assert "data-password-rules" in html and 'minlength="10"' in html
