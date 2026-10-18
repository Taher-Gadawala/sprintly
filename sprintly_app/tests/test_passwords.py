"""FS2101-311/314: the password rules, one test per rule."""
import pytest

import passwords

GOOD = "Orange-Tiger-42!"


def test_a_good_password_passes():
    assert passwords.error_message(GOOD, "someone@example.com", "Some One") is None


@pytest.mark.parametrize("pw, needle", [
    ("Ab1!xyz", "at least 10 characters"),
    ("orange-tiger-42!", "an uppercase letter"),
    ("ORANGE-TIGER-42!", "a lowercase letter"),
    ("Orange-Tiger-Four!", "a number"),
    ("OrangeTiger42xyz", "a special character"),
])
def test_each_missing_requirement_is_named(pw, needle):
    assert needle in passwords.error_message(pw)


def test_several_missing_requirements_are_listed_together():
    msg = passwords.error_message("abc")
    assert "at least 10 characters" in msg and "an uppercase letter" in msg and "a number" in msg and " and " in msg


def test_length_limits():
    assert passwords.error_message("Aa1!" + "x" * 124) is None            # exactly 128
    assert "longer than 128" in passwords.error_message("Aa1!" + "x" * 125)


@pytest.mark.parametrize("pw", ["Password123!", "Qwerty12345!", "P@ssw0rd1234", "Welcome-2024!", "Admin@12345", "Sprintly#2026"])
def test_common_passwords_are_rejected_even_when_decorated(pw):
    assert passwords.error_message(pw) is not None
    assert "common" in passwords.error_message(pw) or passwords.missing_requirements(pw)


def test_name_and_email_are_not_allowed_inside_the_password():
    assert "name" in passwords.error_message("Zebra-Hannah-77!", "hannah@x.com", "Someone Else")
    assert "name" in passwords.error_message("Zebra-Smith-77!", "a@b.com", "Jo Smith")
    assert passwords.error_message("Zebra-Mango-77!", "hannah@x.com", "Jo Smith") is None


def test_very_short_name_pieces_are_ignored():
    assert passwords.error_message("Zebra-Mango-77!", "jo@x.com", "Jo Li") is None


def test_strength_labels():
    assert passwords.strength("abc") == "weak"
    assert passwords.strength("Password123!") == "weak"
    assert passwords.strength("Orange-Tiger-42!") == "strong"
    assert passwords.strength("Zebra-Fig-9!") == "okay"


# ---- the pages that set a password show the rules and the live hint (FS2101-313) ----

def test_profile_and_invite_pages_use_the_live_hint(world, login, app, monkeypatch):
    import database as db
    page = login("member1@demo.com").get("/profile").get_data(as_text=True)
    assert "data-password-rules" in page and "password_hint.js" in page and 'minlength="10"' in page
    assert "At least 8 characters" not in page
    import invites
    from werkzeug.security import generate_password_hash
    uid = db.execute("INSERT INTO users (name,email,password_hash,role,group_id,status) VALUES ('N','n@x.com','!','member',?,'pending')", (world["g1"],))
    invite_page = app.test_client().get(f"/invite/{invites.create_invite(uid)}").get_data(as_text=True)
    assert "data-password-rules" in invite_page and 'minlength="10"' in invite_page


def test_hint_script_and_styles_exist_and_state_the_same_limits():
    import os
    root = os.path.dirname(os.path.dirname(__file__))
    js = open(os.path.join(root, "static", "js", "password_hint.js")).read()
    css = open(os.path.join(root, "static", "css", "style.css")).read()
    assert "MIN = 10" in js and "MAX = 128" in js and "weak" in js and "okay" in js and "strong" in js
    assert ".pw-weak" in css and ".pw-okay" in css and ".pw-strong" in css
    assert (passwords.MIN_LENGTH, passwords.MAX_LENGTH) == (10, 128)
