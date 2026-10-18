"""FS2101-330: text on coloured backgrounds meets WCAG 2.1 AA (4.5:1 for normal text).

The numbers come from the real stylesheet, so changing a colour in style.css to something too pale makes
this fail. Colours that sit on the page, a card or the dark sidebar are listed too."""
import os
import re

import pytest

RAW = open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "css", "style.css"), encoding="utf-8").read()
CSS = re.sub(r"/\*.*?\*/", "", RAW, flags=re.S)             # comments out, so selectors parse cleanly
AA = 4.5


def tokens():
    root = re.search(r":root\s*\{(.*?)\}", CSS, re.S).group(1)
    return dict(re.findall(r"(--[\w-]+)\s*:\s*(#[0-9A-Fa-f]{6})", root))


def resolve(value, toks):
    value = value.strip()
    m = re.match(r"var\((--[\w-]+)\)", value)
    if m:
        return toks[m.group(1)].upper()
    m = re.match(r"#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})\b", value)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)                # #fff -> #ffffff
        return "#" + h.upper()
    raise ValueError(value)


def declarations(selector):
    """All declarations of every rule for exactly this selector, joined (a later rule overrides an earlier one
    because prop() reads the LAST occurrence)."""
    bodies = []
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", CSS):
        if selector in [part.strip() for part in sel.split(",")]:
            bodies.append(body)
    return ";".join(bodies) if bodies else None


def prop(body, name):
    values = re.findall(r"(?<![\w-])" + name + r"\s*:\s*([^;]+)", body)
    return values[-1].strip() if values else None


def luminance(hex_colour):
    h = hex_colour.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(a, b):
    x, y = luminance(a), luminance(b)
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)


# selectors whose rule sets BOTH colour and background
COLOURED = [
    ".btn-primary", ".nav-top-link.active", ".avatar",
    ".badge-urgent", ".badge-high", ".badge-medium", ".badge-low", ".badge-progress", ".badge-todo", ".badge-completed",
    ".badge-role-admin", ".badge-role-manager", ".badge-role-member",
    ".badge-status-planning", ".badge-status-active", ".badge-status-completed",
    ".badge-user-active", ".badge-user-pending", ".badge-user-deactivated", ".badge-in_review", ".badge-overdue",
    ".badge-type-bug", ".badge-type-task", ".badge-type-feature", ".badge-type-us",
    ".flash-success", ".flash-warning", ".forecast-at_risk", ".forecast-early", ".forecast-on_track",
    ".login-alert-error", ".login-alert-success", ".login-alert-warning", ".login-brand",
]


@pytest.mark.parametrize("selector", COLOURED)
def test_text_and_background_of_each_component_meet_aa(selector):
    toks = tokens()
    body = declarations(selector)
    assert body, f"{selector} not found in style.css"
    fg, bg = prop(body, "color"), prop(body, "background")
    assert fg and bg, f"{selector} should set both colour and background"
    got = ratio(resolve(fg, toks), resolve(bg, toks))
    assert got >= AA, f"{selector}: {fg} on {bg} is {got:.2f}:1, needs {AA}:1"


# text colours that sit on the page, a white card, a table header or the dark sidebar
ON_SURFACES = [
    ("a link / hint colour on white", "--primary-dark", "--surface"),
    ("a link on the page background", "--primary-dark", "--bg"),
    ("a link on the orange tint", "--primary-dark", "--primary-tint"),
    ("hint text on white", "--ink-soft", "--surface"),
    ("hint text on the page background", "--ink-soft", "--bg"),
    ("body text on the page background", "--ink", "--bg"),
    ("danger text on white", "--danger", "--surface"),
    ("white on the red overdue badge", None, "--danger"),
    ("success text on its tint", "--success-text", "--success-tint"),
]


@pytest.mark.parametrize("label,fg,bg", ON_SURFACES, ids=[x[0] for x in ON_SURFACES])
def test_text_colours_on_common_surfaces_meet_aa(label, fg, bg):
    toks = tokens()
    a = "#FFFFFF" if fg is None else toks[fg]
    assert ratio(a, toks[bg]) >= AA


@pytest.mark.parametrize("colour", ["#E9DED2", "#A79C8F", "#C9BEB1", "#FFFFFF"])
def test_sidebar_text_colours_meet_aa_on_the_dark_sidebar(colour):
    assert ratio(colour, tokens()["--nav-bg"]) >= AA


def test_every_sidebar_text_colour_in_the_stylesheet_is_one_we_checked():
    sidebar = re.findall(r"\.(?:sidebar|nav-|brand-url|user-)[^{]*\{([^}]*)\}", CSS)
    used = {c.upper() for body in sidebar for c in re.findall(r"(?<![\w-])color\s*:\s*(#[0-9A-Fa-f]{6})", body)}
    unchecked = {c for c in used if ratio(c, tokens()["--nav-bg"]) < AA}
    assert not unchecked, f"sidebar colours below 4.5:1 on the dark sidebar: {sorted(unchecked)}"


def test_the_brand_orange_is_never_used_for_small_text_on_white():
    """#EF5A0C on white is only 3.4:1. It may colour shapes and big numbers, but not text-sized links."""
    toks = tokens()
    assert ratio(toks["--primary"], toks["--surface"]) < AA            # documents WHY the dark tone exists
    assert re.search(r"^a \{ color: var\(--primary-dark\)", CSS, re.M)
    assert not re.search(r"\.btn-primary \{[^}]*background: var\(--primary\)[;\s]", CSS)
