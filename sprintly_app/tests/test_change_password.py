"""FS2101-154: users change their own password."""
from tests.conftest import PASSWORD


def _change(client, current=PASSWORD, new="brand-new-pass1", confirm=None):
    return client.post("/profile", data={"current_password": current, "new_password": new,
                                         "confirm_password": confirm if confirm is not None else new})


def _can_login(app, email, password):
    return app.test_client().post("/login", data={"email": email, "password": password}).status_code == 302


def test_profile_requires_login(app):
    assert app.test_client().get("/profile").status_code == 302


def test_success_changes_the_password(world, login, app):
    client = login("member1@demo.com")
    assert _change(client).status_code == 302
    assert _can_login(app, "member1@demo.com", "brand-new-pass1")
    assert not _can_login(app, "member1@demo.com", PASSWORD)


def test_wrong_current_password_is_rejected(world, login, app):
    _change(login("member1@demo.com"), current="not-my-password")
    assert _can_login(app, "member1@demo.com", PASSWORD)


def test_short_mismatched_or_unchanged_passwords_are_rejected(world, login, app):
    client = login("member1@demo.com")
    _change(client, new="short", confirm="short")
    _change(client, new="long-enough-1", confirm="different-one-2")
    _change(client, new=PASSWORD)
    assert _can_login(app, "member1@demo.com", PASSWORD)


def test_page_has_the_form_and_sidebar_link(world, login):
    page = login("member1@demo.com").get("/profile").get_data(as_text=True)
    assert "Change password" in page and "Account &amp; password" in page
