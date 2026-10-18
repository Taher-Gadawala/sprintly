"""FS2101-299: no route escapes the permission matrix, every POST needs a CSRF token, GETs change nothing."""
import os
import re

import pytest
from werkzeug.security import generate_password_hash

import database as db
from tests.conftest import PASSWORD
from tests.route_matrix import PUBLIC, ROUTES, build_scene, fill


def _rules(app):
    return [r for r in app.url_map.iter_rules() if r.endpoint != "static"]


def _sample(rule):
    """A URL for the rule, with a made-up value for each placeholder."""
    return re.sub(r"<(?:int:)?\w+>", "1", re.sub(r"<(?:path:)?token>", "tok", rule.rule))


# ---- the inventory ----

def test_every_route_is_either_public_or_in_the_matrix(app):
    listed = {r[0] for r in ROUTES}
    unknown = sorted({r.endpoint for r in _rules(app)} - listed - PUBLIC)
    assert not unknown, f"Add these routes to tests/route_matrix.py (decide who may use them): {unknown}"


def test_the_matrix_has_no_stale_entries(app):
    real = {r.endpoint for r in app.url_map.iter_rules()}
    stale = sorted({r[0] for r in ROUTES} - real)
    assert not stale, f"These matrix entries no longer exist: {stale}"


def test_only_the_expected_routes_accept_both_get_and_post(app):
    both = {r.endpoint for r in _rules(app) if "GET" in r.methods and "POST" in r.methods}
    assert both == {"auth.login", "auth.forgot_password", "auth.accept_invite", "auth.reset_password", "auth.profile"}


def test_no_route_uses_put_patch_or_delete(app):
    used = set().union(*(r.methods for r in app.url_map.iter_rules())) - {"GET", "POST", "HEAD", "OPTIONS"}
    assert not used, used


def test_logging_out_is_the_only_get_route_that_changes_anything_about_the_session(app):
    """Everything else that changes data is a POST, so a link or image on another site cannot trigger it."""
    get_only = {r.endpoint for r in _rules(app) if r.methods - {"HEAD", "OPTIONS"} == {"GET"}}
    assert "auth.logout" in get_only                      # logging out by GET is accepted and harmless
    assert not {e for e in get_only if re.search(r"delete|create|edit|move|start|complete|assign|deactivate|reactivate|purge", e)}


# ---- GET requests never write ----

TABLES = ("users", "groups_", "boards", "sprints", "tasks", "time_logs", "history_log", "sprint_members",
          "sprint_carryover", "board_permissions", "login_attempts", "password_resets")


def _snapshot():
    return {t: [tuple(r) for r in db.query(f"SELECT * FROM {t}")] for t in TABLES}


def test_every_get_route_leaves_the_database_exactly_as_it_was(app, login, world, make_sprint, make_task):
    scene = build_scene(world, make_sprint, make_task)
    client = login("admin@demo.com")
    before = _snapshot()
    visited = []
    for endpoint, method, path, data, allowed in ROUTES:
        if method != "GET":
            continue
        resp = client.get(fill(path, scene))
        assert resp.status_code < 500, (path, resp.status_code)
        visited.append(path)
    assert len(visited) == len([r for r in ROUTES if r[1] == "GET"]) and len(visited) >= 14
    assert _snapshot() == before


# ---- CSRF on every POST ----

def _post_rules(app):
    return [r for r in _rules(app) if "POST" in r.methods]


def test_every_post_route_refuses_a_request_with_no_token(csrf_app):
    client = csrf_app.test_client()
    client.get("/login")                                  # starts a session, like a real visitor
    failures = []
    for rule in _post_rules(csrf_app):
        resp = client.post(_sample(rule), data={})
        if resp.status_code != 400:
            failures.append((rule.rule, resp.status_code))
    assert not failures, f"These POST routes did not demand a CSRF token: {failures}"


def test_every_post_route_refuses_a_wrong_token(csrf_app):
    client = csrf_app.test_client()
    client.get("/login")
    failures = [(r.rule, client.post(_sample(r), data={"csrf_token": "not-the-token"}).status_code)
                for r in _post_rules(csrf_app)]
    assert all(code == 400 for _, code in failures), failures


def test_every_post_route_refuses_a_token_from_someone_elses_session(csrf_app):
    mine, theirs = csrf_app.test_client(), csrf_app.test_client()
    mine.get("/login")
    page = theirs.get("/login").get_data(as_text=True)
    other_token = re.search(r'name="csrf-token" content="(\w+)"', page).group(1)
    bad = [r.rule for r in _post_rules(csrf_app)
           if mine.post(_sample(r), data={"csrf_token": other_token}).status_code != 400]
    assert not bad, bad


def test_a_signed_out_post_is_refused_by_csrf_before_anything_else(csrf_app):
    assert csrf_app.test_client().post("/groups", data={"name": "x"}).status_code == 400


def test_the_header_form_of_the_token_works_for_fetch_requests(csrf_app, world):
    client = csrf_app.test_client()
    page = client.get("/login").get_data(as_text=True)
    token = re.search(r'name="csrf-token" content="(\w+)"', page).group(1)
    resp = client.post("/login", data={"email": "manager@demo.com", "password": PASSWORD}, headers={"X-CSRF-Token": token})
    assert resp.status_code == 302


def test_the_token_changes_when_someone_logs_in(csrf_app, world):
    """A token planted before login is useless afterwards (session fixation)."""
    client = csrf_app.test_client()
    before = re.search(r'name="csrf-token" content="(\w+)"', client.get("/login").get_data(as_text=True)).group(1)
    client.post("/login", data={"email": "manager@demo.com", "password": PASSWORD, "csrf_token": before})
    after = re.search(r'name="csrf-token" content="(\w+)"', client.get("/").get_data(as_text=True)).group(1)
    assert after != before


def test_every_form_in_the_pages_gets_the_token_added(csrf_app, world):
    """csrf.js adds the hidden input to every form; the page must load that script and expose the token."""
    client = csrf_app.test_client()
    page = client.get("/login").get_data(as_text=True)
    assert 'name="csrf-token"' in page and "js/csrf.js" in page
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "js", "csrf.js")
    assert "csrf_token" in open(path, encoding="utf-8").read()
