"""Running the tests must never send real email, even with real SMTP settings in .env."""
import os
import smtplib

import mailer


def test_smtp_settings_from_env_are_hidden_from_every_test():
    for name in ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "MAIL_FROM"):
        assert name not in os.environ


def test_a_send_with_no_smtp_settings_reaches_no_mail_server():
    # SMTP_HOST is unset, so the mailer must not even try to open a connection.
    mailer.send_email("evil@example.com", "Subject", "Body")


def test_opening_a_real_smtp_connection_in_a_test_is_refused():
    try:
        smtplib.SMTP("smtp.gmail.com", 587)
    except RuntimeError as e:
        assert "real email" in str(e)
    else:
        raise AssertionError("smtplib.SMTP was not blocked")
