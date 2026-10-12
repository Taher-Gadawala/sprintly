"""FS2101-321: 5 wrong passwords within 15 minutes block that email for 15 minutes."""
from datetime import timedelta

import pytest

import database as db
import lockout
import timeutil
from tests.conftest import PASSWORD

EMAIL = "member1@demo.com"


def _try(app_or_client, email=EMAIL, password="wrong-password"):
    client = app_or_client.test_client() if hasattr(app_or_client, "test_client") else app_or_client
    return client.post("/login", data={"email": email, "password": password})


def _fail(app, times, email=EMAIL):
    client = app.test_client()
    return [_try(client, email) for _ in range(times)]


def _move_clock(monkeypatch, minutes):
    real = timeutil.now_utc
    monkeypatch.setattr(timeutil, "now_utc", lambda: real() + timedelta(minutes=minutes))


def test_four_failures_do_not_block(world, app):
    responses = _fail(app, 4)
    assert all(r.status_code == 200 for r in responses)
    assert _try(app, password=PASSWORD).status_code == 302


def test_fifth_failure_blocks_and_even_the_right_password_is_refused(world, app):
    responses = _fail(app, 5)
    assert responses[-1].status_code == 429 and "blocked for 15 minutes" in responses[-1].get_data(as_text=True)
    refused = _try(app, password=PASSWORD)
    assert refused.status_code == 429
    page = refused.get_data(as_text=True)
    assert "Too many failed log-in attempts" in page and "15 minutes" in page


def test_attempts_during_the_block_do_not_extend_it(world, app):
    _fail(app, 5)
    first = lockout.minutes_left(EMAIL)
    for _ in range(5):
        _try(app)
    assert lockout.minutes_left(EMAIL) == first


def test_block_ends_after_15_minutes(world, app, monkeypatch):
    _fail(app, 5)
    _move_clock(monkeypatch, 14)
    assert _try(app, password=PASSWORD).status_code == 429
    _move_clock(monkeypatch, 16)
    assert _try(app, password=PASSWORD).status_code == 302


def test_a_successful_login_resets_the_count(world, app):
    _fail(app, 4)
    assert _try(app, password=PASSWORD).status_code == 302
    assert db.query("SELECT * FROM login_attempts WHERE email=?", (EMAIL,)) == []
    _fail(app, 4)                                   # four more is still fine: the count started again
    assert _try(app, password=PASSWORD).status_code == 302


def test_failures_more_than_15_minutes_apart_do_not_add_up(world, app, monkeypatch):
    _fail(app, 4)
    _move_clock(monkeypatch, 20)
    _fail(app, 1)
    assert not lockout.is_locked(EMAIL)
    assert db.query("SELECT failures FROM login_attempts WHERE email=?", (EMAIL,), one=True)["failures"] == 1


def test_unknown_emails_get_the_same_messages_and_the_same_block(app):
    ghost = "nobody@nowhere.com"
    first = _fail(app, 1, ghost)[0]
    assert "Incorrect email or password." in first.get_data(as_text=True)
    last = _fail(app, 4, ghost)[-1]
    assert last.status_code == 429 and "blocked for 15 minutes" in last.get_data(as_text=True)
    assert _try(app, ghost, "anything").status_code == 429


def test_the_message_does_not_reveal_whether_the_account_exists(world, app):
    known = _fail(app, 1)[0].get_data(as_text=True)
    unknown = _fail(app, 1, "ghost@nowhere.com")[0].get_data(as_text=True)
    assert "Incorrect email or password." in known and "Incorrect email or password." in unknown


def test_one_email_being_blocked_does_not_block_others(world, app):
    _fail(app, 5)
    assert _try(app, "member2@demo.com", PASSWORD).status_code == 302


def test_email_case_and_spaces_do_not_dodge_the_limit(world, app):
    client = app.test_client()
    for variant in ("MEMBER1@demo.com", " member1@demo.com", "Member1@Demo.com", "member1@demo.com", "member1@DEMO.com"):
        _try(client, variant)
    assert lockout.is_locked(EMAIL)


def test_failures_are_stored_in_the_database_not_in_memory(world, app):
    _fail(app, 3)
    row = db.query("SELECT failures, locked_until FROM login_attempts WHERE email=?", (EMAIL,), one=True)
    assert row["failures"] == 3 and row["locked_until"] is None


def test_pending_accounts_count_as_failures_too(world, app):
    db.execute("INSERT INTO users (name,email,password_hash,role,group_id,status) VALUES ('P','p@x.com','!','member',?,'pending')", (world["g1"],))
    assert _fail(app, 5, "p@x.com")[-1].status_code == 429


def test_old_quiet_rows_are_cleaned_up(world, app):
    old = (timeutil.now_utc() - timedelta(days=3)).strftime("%Y-%m-%d %H:%M:%S")
    db.execute("INSERT INTO login_attempts (email, failures, window_start) VALUES ('old@x.com', 2, ?)", (old,))
    _fail(app, 1)
    assert db.query("SELECT * FROM login_attempts WHERE email='old@x.com'") == []
