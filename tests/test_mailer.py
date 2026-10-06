"""FS2101-171: in developer mode the email is printed in the terminal AND sent when SMTP is set up."""
import pytest

import email_backup.mailer as mailer


class FakeSMTP:
    """Stands in for the real mail server so the tests never send anything."""
    sent = []
    fail = False

    def __init__(self, host, port, timeout=None):
        if FakeSMTP.fail:
            raise OSError("server down")
        self.host = host

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        pass

    def login(self, user, password):
        pass

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for name in ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "MAIL_FROM", "FLASK_DEBUG"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    FakeSMTP.sent, FakeSMTP.fail = [], False


def _send():
    return mailer.send_email("sam@example.com", "You're invited", "Open http://127.0.0.1:5000/invite/abc")


def test_debug_on_without_smtp_prints_only(monkeypatch, capsys):
    monkeypatch.setenv("FLASK_DEBUG", "1")
    assert _send() is True
    assert "/invite/abc" in capsys.readouterr().out and FakeSMTP.sent == []


def test_debug_on_with_smtp_prints_AND_sends(monkeypatch, capsys):
    monkeypatch.setenv("FLASK_DEBUG", "1")
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    assert _send() is True
    out = capsys.readouterr().out
    assert "/invite/abc" in out and "also being sent by email" in out
    assert len(FakeSMTP.sent) == 1 and FakeSMTP.sent[0]["To"] == "sam@example.com"


def test_debug_on_with_smtp_down_still_prints_but_reports_the_failure(monkeypatch, capsys):
    monkeypatch.setenv("FLASK_DEBUG", "1")
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    FakeSMTP.fail = True
    assert _send() is False                                   # the page can honestly say the email did not go
    assert "/invite/abc" in capsys.readouterr().out           # but the backup link is in the terminal


def test_debug_off_with_smtp_sends_and_prints_nothing(monkeypatch, capsys):
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    assert _send() is True
    assert capsys.readouterr().out == "" and len(FakeSMTP.sent) == 1


def test_debug_off_without_smtp_reports_failure_and_prints_nothing(capsys):
    assert _send() is False
    assert capsys.readouterr().out == "" and FakeSMTP.sent == []
