"""FS2101-299: who may use every route. The rules live in tests/route_matrix.py."""
import pytest

import database as db
from tests.conftest import PASSWORD
from tests.route_matrix import EMAILS, ROLES, ROUTES, build_scene, fill


@pytest.fixture
def scene(world, make_sprint, make_task):
    return build_scene(world, make_sprint, make_task)


def _client(role, app, login):
    return app.test_client() if role == "anonymous" else login(EMAILS[role])


def _call(client, method, path, data):
    return client.get(path) if method == "GET" else client.post(path, data=data)


def _is_login_redirect(resp):
    return resp.status_code == 302 and "/login" in resp.headers.get("Location", "")


CASES = [(endpoint, role, method, path, data, role in allowed)
         for endpoint, method, path, data, allowed in ROUTES for role in ROLES]


@pytest.mark.parametrize("endpoint,role,method,path,data,allowed", CASES,
                         ids=[f"{c[0]}|{c[1]}" for c in CASES])
def test_route_is_open_only_to_the_roles_that_should_have_it(app, login, scene, endpoint, role, method, path, data, allowed):
    client = _client(role, app, login)
    resp = _call(client, method, fill(path, scene), {k: fill(v, scene) for k, v in data.items()})
    if role == "anonymous":
        assert _is_login_redirect(resp), f"{method} {path} must send a signed-out visitor to the login page, got {resp.status_code}"
    elif allowed:
        assert resp.status_code not in (401, 403) and resp.status_code < 500 and not _is_login_redirect(resp), \
            f"{role} should be allowed to {method} {path} but got {resp.status_code}"
    else:
        assert resp.status_code == 403, f"{role} must be refused on {method} {path} (403) but got {resp.status_code}"


# ---- a refusal must not have changed anything ----

DESTRUCTIVE_AS_TEAMMATE = [
    ("/boards/{board}/delete", {}),
    ("/tasks/{task}/delete", {}),
    ("/tasks/{task}/edit", {"title": "Hacked"}),
    ("/sprints/{sprint_active}/complete", {"carry": "backlog"}),
    ("/team/{target_user}/deactivate", {}),
    ("/boards/{board}/edit", {"name": "Hacked"}),
]


@pytest.mark.parametrize("path,data", DESTRUCTIVE_AS_TEAMMATE, ids=[p for p, _ in DESTRUCTIVE_AS_TEAMMATE])
def test_a_refused_request_leaves_the_data_untouched(app, login, scene, path, data):
    before = {t: db.query(f"SELECT * FROM {t}") for t in ("boards", "tasks", "sprints", "users")}
    snapshot = {t: [tuple(r) for r in rows] for t, rows in before.items()}
    assert login("member2@demo.com").post(fill(path, scene), data=data).status_code == 403
    after = {t: [tuple(r) for r in db.query(f"SELECT * FROM {t}")] for t in snapshot}
    assert after == snapshot


def test_the_matrix_actually_exercises_every_role(scene):
    assert {c[1] for c in CASES} == set(ROLES) and len(CASES) >= 200
