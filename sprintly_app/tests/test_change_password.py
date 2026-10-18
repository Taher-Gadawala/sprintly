"""FS2101-154: users change their own password."""
from tests.conftest import PASSWORD


def _change(client, current=PASSWORD, new="Brand-New-Pass1!", confirm=None):
    return client.post("/profile", data={"current_password": current, "new_password": new,
                                         "confirm_password": confirm if confirm is not None else new})


def _can_login(app, email, password):
    return app.test_client().post("/login", data={"email": email, "password": password}).status_code == 302


def test_profile_requires_login(app):
    assert app.test_client().get("/profile").status_code == 302


def test_success_changes_the_password(world, login, app):
    client = login("member1@demo.com")
    assert _change(client).status_code == 302
    assert _can_login(app, "member1@demo.com", "Brand-New-Pass1!")
    assert not _can_login(app, "member1@demo.com", PASSWORD)


def test_wrong_current_password_is_rejected(world, login, app):
    _change(login("member1@demo.com"), current="not-my-password")
    assert _can_login(app, "member1@demo.com", PASSWORD)


def test_short_mismatched_or_unchanged_passwords_are_rejected(world, login, app):
    client = login("member1@demo.com")
    _change(client, new="short", confirm="short")
    _change(client, new="Long-enough-1!", confirm="Different-one-2!")
    _change(client, new=PASSWORD)
    assert _can_login(app, "member1@demo.com", PASSWORD)


def test_weak_new_passwords_are_rejected_with_the_reason(world, login, app):
    client = login("member1@demo.com")
    for weak, reason in [("alllowercase1!", "uppercase"), ("Password123!", "too common"),
                         ("Sam-Zebra-7788!", "cannot contain your name")]:
        page = _change(client, new=weak).get_data(as_text=True)
        assert reason in page, weak
    assert _can_login(app, "member1@demo.com", PASSWORD)


def test_new_password_must_differ_from_the_current_one(world, login, app):
    from werkzeug.security import generate_password_hash
    import database as db
    db.execute("UPDATE users SET password_hash=? WHERE email='member1@demo.com'", (generate_password_hash("Strong-Pass-99!"),))
    client = app.test_client()
    client.post("/login", data={"email": "member1@demo.com", "password": "Strong-Pass-99!"})
    page = _change(client, current="Strong-Pass-99!", new="Strong-Pass-99!").get_data(as_text=True)
    assert "different from your current" in page


def test_page_has_the_form_and_sidebar_link(world, login):
    page = login("member1@demo.com").get("/profile").get_data(as_text=True)
    assert "Change password" in page and "Account &amp; password" in page
