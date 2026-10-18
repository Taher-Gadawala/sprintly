"""FS2101-331: automated accessibility checks on the rendered pages.

These cannot replace a human with a keyboard or a screen reader (see docs/ACCESSIBILITY.md for the manual
checklist) but they catch the mistakes that creep back in: an input with no label, two elements with the same
id, a chart with no description, a page with two <h1>s, a missing skip link."""
import re
from html.parser import HTMLParser

import pytest

import database as db

VOID = {"input", "br", "img", "meta", "link", "hr", "source", "area", "base", "col", "embed", "param", "track", "wbr"}


class Audit(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.issues, self.stack = [], []
        self.ids, self.label_for, self.controls = [], set(), []
        self.headings, self.h1 = [], 0
        self.lang = self.title = self.viewport = self.skip = False
        self.tables, self.tables_with_th = 0, 0
        self.text_of = {}              # element index -> collected text, for buttons / links / labels
        self._open = []                # open elements we are collecting text for
        self._in_title = False
        self.main_id = False
        self.first_focusable = None

    # -- helpers
    def _collect(self, kind, attrs):
        entry = {"kind": kind, "attrs": attrs, "text": ""}
        self._open.append(entry)
        return entry

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "html":
            self.lang = bool(a.get("lang"))
        elif tag == "title":
            self._in_title = True
        elif tag == "meta" and a.get("name") == "viewport":
            self.viewport = True
        elif tag == "main" and a.get("id") == "main":
            self.main_id = True
        elif re.fullmatch(r"h[1-6]", tag):
            level = int(a.get("aria-level") or tag[1])
            self.headings.append(level)
            self.h1 += tag == "h1"
        elif tag == "table":
            self.tables += 1
            self._table_has_th = False
            self.stack.append(("table", None))
        elif tag == "th":
            self.tables_with_th += 1 if self.stack and self.stack[-1][0] == "table" and not getattr(self, "_th_seen", False) else 0
            self._th_seen = True
        if tag in ("a", "button", "label", "summary", "legend"):
            entry = self._collect(tag, a)
            if tag == "label":
                if a.get("for"):
                    self.label_for.add(a["for"])
                entry["controls"] = []
            if tag == "a" and a.get("href") and self.first_focusable is None:
                self.first_focusable = a
            if tag == "a" and a.get("class") == "skip-link":
                self.skip = a.get("href") == "#main"
        if tag in ("input", "select", "textarea"):
            if tag == "input" and a.get("type") in ("hidden", "submit", "button", "image"):
                return
            wrapped = any(e["kind"] == "label" for e in self._open)
            for e in self._open:
                if e["kind"] == "label":
                    e["controls"].append(a)
            self.controls.append({"tag": tag, "attrs": a, "wrapped": wrapped})
        if tag == "canvas" and not (a.get("aria-label") or a.get("aria-labelledby")):
            self.issues.append(f"canvas #{a.get('id')} has no aria-label")
        if tag == "img" and "alt" not in a:
            self.issues.append(f"img {a.get('src')} has no alt")
        if tag == "img" and a.get("alt"):
            for e in self._open:
                e["text"] += " " + a["alt"]

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag == "table":
            if self.stack and self.stack[-1][0] == "table":
                self.stack.pop()
            self._th_seen = False
        if tag in ("a", "button", "label", "summary", "legend") and self._open:
            for i in range(len(self._open) - 1, -1, -1):
                if self._open[i]["kind"] == tag:
                    entry = self._open.pop(i)
                    name = (entry["attrs"].get("aria-label") or entry["attrs"].get("title") or entry["text"]).strip()
                    if tag in ("a", "button") and not name and not (tag == "a" and not entry["attrs"].get("href")):
                        self.issues.append(f"<{tag}> with no name: {entry['attrs']}")
                    if tag == "label":
                        for c in entry["controls"]:
                            self.text_of[id(c)] = name
                        self.label_text = getattr(self, "label_text", {})
                        if entry["attrs"].get("for"):
                            self.label_text[entry["attrs"]["for"]] = name
                    break

    def handle_data(self, data):
        if self._in_title and data.strip():
            self.title = True
        for e in self._open:
            e["text"] += " " + data


def audit(html):
    p = Audit()
    p.feed(html)
    issues = list(p.issues)
    if not p.lang:
        issues.append("<html> has no lang")
    if not p.title:
        issues.append("page has no <title>")
    if not p.viewport:
        issues.append("no viewport meta tag")
    if p.h1 != 1:
        issues.append(f"{p.h1} <h1> elements, expected 1")
    last = 0
    for level in p.headings:
        if last and level > last + 1:
            issues.append(f"heading jumps from level {last} to {level}")
        last = level
    seen = set()
    for i in p.ids:
        if i in seen:
            issues.append(f"duplicate id {i!r}")
        seen.add(i)
    label_text = getattr(p, "label_text", {})
    for c in p.controls:
        a = c["attrs"]
        named = (a.get("aria-label") or "").strip() or a.get("aria-labelledby") or a.get("title")
        if not named and a.get("id") and label_text.get(a["id"]):
            named = True
        if not named and c["wrapped"] and p.text_of.get(id(a), "").strip():
            named = True
        if not named:
            issues.append(f"<{c['tag']} name={a.get('name')!r}> has no accessible name")
    return issues, p


def _fetch(client, url):
    resp = client.get(url, follow_redirects=True)
    assert resp.status_code == 200, f"{url} -> {resp.status_code}"
    return resp.get_data(as_text=True)


@pytest.fixture
def busy(world, make_sprint, make_task):
    """A board with a running sprint, a planning sprint, a finished sprint and tasks in every stage."""
    active = make_sprint(status="active", scrum_master=world["m1"], name="Running")
    planning = make_sprint(status="planning", scrum_master=world["m2"], name="Planned")
    done = make_sprint(status="completed", scrum_master=world["m1"], name="Finished")
    tasks = [make_task(f"T{i}", assignee=world["m1"], sprint_id=active, stage=stage, type=kind, priority=prio)
             for i, (stage, kind, prio) in enumerate([("todo", "bug", "urgent"), ("in_progress", "feature", "high"),
                                                      ("in_review", "us", "medium"), ("completed", "task", "low")])]
    make_task("Planned task", assignee=world["m2"], sprint_id=planning)
    make_task("Backlog task")
    make_task("Old task", assignee=world["m1"], sprint_id=done, stage="completed")
    return dict(active=active, planning=planning, done=done, tasks=tasks)


def _pages(world, busy):
    b, g = world["board"], world["g1"]
    return [
        f"/boards/{b}", f"/sprints/{busy['active']}", f"/sprints/{busy['active']}/report",
        f"/sprints/{busy['done']}/report", f"/tasks/{busy['tasks'][0]}", f"/groups/{g}", f"/groups/{g}/history",
        "/", "/team", "/profile",
    ]


@pytest.mark.parametrize("who", ["manager@demo.com", "admin@demo.com"])
def test_every_page_passes_the_automated_checks(world, busy, login, who):
    client = login(who)
    problems = {}
    for url in _pages(world, busy):
        issues, _ = audit(_fetch(client, url))
        if issues:
            problems[url] = sorted(set(issues))
    assert not problems, problems


def test_member_pages_pass_too(world, busy, login):
    client = login("member1@demo.com")
    problems = {}
    for url in ("/my-tasks", f"/boards/{world['board']}", f"/tasks/{busy['tasks'][1]}", "/profile"):
        issues, _ = audit(_fetch(client, url))
        if issues:
            problems[url] = sorted(set(issues))
    assert not problems, problems


def test_signed_out_pages_pass(app):
    client = app.test_client()
    for url in ("/login", "/forgot"):
        issues, _ = audit(_fetch(client, url))
        assert not issues, (url, issues)


def test_the_error_page_passes(world, login):
    resp = login("manager@demo.com").get("/no-such-page")
    assert resp.status_code == 404
    issues, _ = audit(resp.get_data(as_text=True))
    assert not issues, issues


def test_invite_and_reset_pages_pass(world, app):
    import invites
    import resets
    invite = invites.create_invite(world["m1"])
    db.execute("UPDATE users SET status='pending' WHERE id=?", (world["m1"],))
    client = app.test_client()
    issues, _ = audit(_fetch(client, f"/invite/{invite}"))
    assert not issues, issues
    issues, _ = audit(_fetch(client, f"/reset/{resets.create(world['m2'])}"))
    assert not issues, issues


# ---- the skip link and landmarks ----

def test_skip_link_is_the_first_link_and_points_at_main(world, login):
    html = _fetch(login("manager@demo.com"), "/")
    _, p = audit(html)
    assert p.skip and p.main_id
    assert p.first_focusable.get("class") == "skip-link"


def test_every_page_loads_the_keyboard_script(world, login):
    assert "js/a11y.js" in _fetch(login("manager@demo.com"), "/team")


def test_the_main_navigation_is_named_and_marks_the_current_page(world, login):
    html = _fetch(login("manager@demo.com"), "/team")
    assert 'aria-label="Main"' in html
    assert re.search(r'class="nav-top-link active"\s+aria-current=page', html)


def test_decorative_icons_are_hidden_from_screen_readers(world, login):
    html = _fetch(login("manager@demo.com"), "/team")
    assert 'class="nav-icon" aria-hidden="true"' in html and 'class="nav-icon">' not in html


# ---- popups ----

def test_popups_have_a_labelled_close_button(world, busy, login):
    html = _fetch(login("manager@demo.com"), f"/boards/{world['board']}")
    closes = re.findall(r'<button[^>]*class="modal-close"[^>]*>', html)
    assert closes and all('aria-label="Close"' in c for c in closes)


# ---- specific controls that were broken before ----

def test_permission_selects_say_whose_permission_they_are(world, busy, login):
    html = _fetch(login("manager@demo.com"), f"/boards/{world['board']}")
    assert 'aria-label="Permission for Sam Developer"' in html
    assert '<th scope="col">Permission</th>' in html


def test_password_fields_are_tied_to_their_labels(world, login):
    html = _fetch(login("member1@demo.com"), "/profile")
    for field in ("profile-current", "profile-new", "profile-confirm"):
        assert f'for="{field}"' in html and f'id="{field}"' in html


def test_the_charts_have_text_descriptions(world, busy, login):
    html = _fetch(login("manager@demo.com"), f"/sprints/{busy['active']}")
    assert re.search(r'<canvas id="burndownChart" role="img" aria-label="Burndown chart', html)
    assert re.search(r'<canvas id="effortChart" role="img" aria-label="Accumulated effort', html)
    assert 'id="forecastStatus"' in html                       # the same message, as plain text


def test_the_velocity_chart_has_a_table_version(world, login):
    html = _fetch(login("manager@demo.com"), f"/boards/{world['board']}")
    assert "Show the numbers as a table" in html and 'aria-label="Velocity chart"' in html


# ---- the audit itself must be able to fail ----

def test_the_audit_catches_the_mistakes_it_is_meant_to_catch():
    bad = ('<html><head><title>x</title><meta name="viewport" content="width=device-width"></head><body>'
           '<h1>A</h1><h1>B</h1><h4>skip</h4><label>Name</label><input name="n"><div id="d"></div><div id="d"></div>'
           '<button></button><canvas id="c"></canvas></body></html>')
    issues, _ = audit(bad)
    text = " | ".join(issues)
    for expected in ("no lang", "2 <h1>", "jumps", "has no accessible name", "duplicate id", "<button> with no name", "canvas #c"):
        assert expected in text, (expected, text)


def test_the_audit_accepts_every_way_of_naming_a_control():
    good = ('<html lang="en"><head><title>x</title><meta name="viewport" content="x"></head><body><h1>A</h1>'
            '<label for="a">First</label><input id="a">'
            '<label>Second <input name="b"></label>'
            '<input name="c" aria-label="Third"><select name="d" aria-labelledby="a"></select></body></html>')
    issues, _ = audit(good)
    assert not issues, issues
