"""FS2101-381: moving a card reloads the board, and the page must come back at the same place."""
import os

JS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "js", "keep_scroll.js")


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def test_every_page_loads_the_keep_scroll_script_before_drag_and_drop(world, login):
    html = login("manager@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    assert "js/keep_scroll.js" in html
    assert html.index("js/keep_scroll.js") < html.index("js/dragdrop.js")   # dragdrop.js calls it
    assert login("manager@demo.com").get("/static/js/keep_scroll.js").status_code == 200


def test_move_buttons_ask_to_keep_the_scroll_position(world, login, make_sprint, make_task):
    sid = make_sprint(status="active")
    make_task("Card", assignee=world["m1"], sprint_id=sid, stage="todo")
    html = login("member1@demo.com").get(f"/boards/{world['board']}").get_data(as_text=True)
    move_forms = [part.split(">")[0] for part in html.split('<form method="POST" action="')[1:] if part.split('"')[0].endswith("/move")]
    assert move_forms and all("data-keep-scroll" in f for f in move_forms)


def test_drag_and_drop_saves_the_position_before_it_reloads():
    js = _read(os.path.join(os.path.dirname(JS), "dragdrop.js"))
    save, reload_ = js.index("sprintlyKeepScroll()"), js.index("window.location.reload()")
    assert save < reload_


def test_the_script_only_restores_the_same_address_soon_after_and_survives_blocked_storage():
    js = _read(JS)
    assert "saved.page !== here()" in js          # another page opens at the top as normal
    assert "MAX_AGE_MS" in js                     # only a reload within a few seconds
    assert js.count("try {") >= 2 and "catch (e)" in js   # blocked storage never breaks the page
