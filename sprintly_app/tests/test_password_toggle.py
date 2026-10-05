"""FS2101-268: every password field gets a show/hide (eye) button."""
import os
import re

import database as db
import invites

ROOT = os.path.dirname(os.path.dirname(__file__))


def _js():
    return open(os.path.join(ROOT, "static", "js", "ui.js")).read()


def _invite_token(world):
    uid = db.execute("INSERT INTO users (name,email,password_hash,role,group_id,status) VALUES ('New','new@x.com',?,'member',?,'pending')",
                     (invites.UNUSABLE_PASSWORD, world["g1"]))
    return invites.create_invite(uid)


def test_script_adds_an_accessible_toggle_to_every_password_field():
    js = _js()
    for needed in ('input[type="password"]', "password-toggle", "Show password", "Hide password", "aria-pressed", 'type = \'button\''):
        assert needed in js, needed


def test_each_page_with_password_fields_loads_the_script(world, login, app):
    pages = {
        "login (1 field)": (app.test_client().get("/login").get_data(as_text=True), 1),
        "invite (2 fields)": (app.test_client().get(f"/invite/{_invite_token(world)}").get_data(as_text=True), 2),
        "change password (3 fields)": (login("member1@demo.com").get("/profile").get_data(as_text=True), 3),
    }
    for name, (html, count) in pages.items():
        assert len(re.findall(r'type="password"', html)) == count, name
        assert "js/ui.js" in html, name


def test_the_icon_is_styled_and_keyboard_friendly():
    css = open(os.path.join(ROOT, "static", "css", "style.css")).read()
    assert ".password-toggle" in css and ".password-toggle:focus-visible" in css
