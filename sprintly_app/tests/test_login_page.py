"""FS2101-351: the redesigned login page."""
import os

from tests.conftest import PASSWORD

ROOT = os.path.dirname(os.path.dirname(__file__))


def _css():
    return open(os.path.join(ROOT, "static", "css", "style.css")).read()


def test_page_has_brand_panel_form_and_accessible_labels(app):
    html = app.test_client().get("/login").get_data(as_text=True)
    assert "login-brand" in html and "login-form" in html
    assert '<label for="email">' in html and '<label for="password">' in html
    assert 'id="email"' in html and 'id="password"' in html
    assert "<h1" in html and 'aria-labelledby="login-title"' in html


def test_fresh_page_focuses_the_email_field(app):
    html = app.test_client().get("/login").get_data(as_text=True)
    email_tag = html.split('id="email"')[1].split(">")[0]
    password_tag = html.split('id="password"')[1].split(">")[0]
    assert "autofocus" in email_tag and "autofocus" not in password_tag


def test_failed_login_keeps_the_email_and_focuses_the_password(world, app):
    resp = app.test_client().post("/login", data={"email": "Member1@Demo.com", "password": "nope"})
    html = resp.get_data(as_text=True)
    assert 'value="member1@demo.com"' in html
    email_tag = html.split('id="email"')[1].split(">")[0]
    password_tag = html.split('id="password"')[1].split(">")[0]
    assert "autofocus" not in email_tag and "autofocus" in password_tag
    assert 'value="nope"' not in html                                  # the password is never sent back


def test_error_is_shown_inline_once_and_is_announced(world, app):
    html = app.test_client().post("/login", data={"email": "member1@demo.com", "password": "nope"}).get_data(as_text=True)
    assert html.count("Incorrect email or password.") == 1
    assert 'role="alert"' in html and "toast-stack" not in html


def test_empty_fields_get_a_clear_message_and_do_not_count_as_failures(world, app):
    client = app.test_client()
    for _ in range(6):
        resp = client.post("/login", data={"email": "member1@demo.com", "password": ""})
    assert resp.status_code == 400 and "Enter both your email and your password." in resp.get_data(as_text=True)
    assert client.post("/login", data={"email": "member1@demo.com", "password": PASSWORD}).status_code == 302


def test_success_still_redirects(world, app):
    assert app.test_client().post("/login", data={"email": "member1@demo.com", "password": PASSWORD}).status_code == 302


def test_other_pages_still_show_toast_messages(world, login):
    client = login("manager@demo.com")
    client.post("/boards/%d/tasks" % world["board"], data={"title": ""})
    html = client.get("/boards/%d" % world["board"]).get_data(as_text=True)
    assert "Task title is required." in html and "toast-stack" in html


def test_login_styles_use_the_orange_theme_and_a_phone_layout():
    css = _css()
    assert "background: var(--primary-dark)" in css.split(".login-brand")[1].split("}")[0]
    assert "@media (max-width: 760px)" in css and "grid-template-columns: 1fr" in css.split("@media (max-width: 760px)")[-1]


def test_login_button_and_panel_meet_contrast_4_5_to_1():
    def lum(hex_):
        rgb = [int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    css = _css()
    dark = [l for l in css.splitlines() if l.strip().startswith("--primary-dark:")][0].split("#")[1][:6]
    ratio = 1.05 / (lum("#" + dark) + 0.05)                           # white text on the dark orange
    assert ratio >= 4.5, ratio


def test_logo_files_exist_and_are_served(app):
    client = app.test_client()
    for name in ("sprintly-logo.png", "sprintly-icon.png", "favicon.png"):
        assert os.path.getsize(os.path.join(ROOT, "static", "img", name)) > 0
        resp = client.get("/static/img/" + name)
        assert resp.status_code == 200 and resp.data.startswith(b"\x89PNG")


def test_login_page_shows_the_logo_with_alt_text_and_sets_the_favicon(app):
    html = app.test_client().get("/login").get_data(as_text=True)
    assert 'src="/static/img/sprintly-logo.png"' in html and 'alt="Sprintly"' in html
    assert 'rel="icon"' in html and "/static/img/favicon.png" in html


def test_sidebar_uses_the_icon_as_a_decorative_image(world, login):
    html = login("member1@demo.com").get("/my-tasks").get_data(as_text=True)
    assert 'src="/static/img/sprintly-icon.png"' in html
    assert 'class="mark"' in html and 'alt=""' in html
