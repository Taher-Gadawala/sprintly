"""FS2101-168: no browser popups, toasts for messages, empty states, responsive basics."""
import glob
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(__file__))


def test_no_template_uses_inline_confirm_any_more():
    for path in glob.glob(os.path.join(ROOT, "templates", "*.html")):
        assert "return confirm(" not in open(path).read(), path


def test_destructive_forms_use_data_confirm(world, login, make_task):
    make_task("Deletable", created_by=world["manager"])
    page = login("manager@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert 'data-confirm="Delete this task?"' in page
    assert 'data-confirm="Delete this board?' in page
    assert "js/ui.js" in page


def test_ui_script_and_dialog_code_are_served(app):
    js = app.test_client().get("/static/js/ui.js")
    assert js.status_code == 200 and b"data-confirm" in js.data and b"showModal" in js.data


def test_flash_messages_render_as_toasts(world, login, make_task):
    client = login("manager@demo.com")
    page = client.post(f"/boards/{world['board']}/tasks", data={"title": ""}, follow_redirects=True).get_data(as_text=True)
    assert 'class="toast toast-error"' in page and "Task title is required." in page and "toast-close" in page


def test_empty_board_columns_show_hints(world, login):
    page = login("manager@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert "Backlog is empty" in page and "empty-mini" in page


def test_empty_sprint_columns_show_hints(world, login, make_sprint):
    sprint = make_sprint(status="active")
    page = login("manager@demo.com").get(f"/sprints/{sprint}").get_data(as_text=True)
    assert "Nothing waiting" in page and "Nothing completed yet" in page


def test_pages_declare_a_mobile_viewport_and_responsive_css_exists(app):
    assert b'name="viewport"' in app.test_client().get("/login").data
    css = open(os.path.join(ROOT, "static", "css", "style.css")).read()
    assert "@media (max-width: 560px)" in css and "pointer: coarse" in css
