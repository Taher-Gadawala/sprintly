"""FS2101-266: the sprint page serves Chart.js itself and has a fallback if a chart cannot load."""
import os

ROOT = os.path.dirname(os.path.dirname(__file__))


def test_sprint_page_uses_our_own_chart_library_not_an_outside_site(world, login, make_sprint):
    sprint = make_sprint(status="active")
    page = login("manager@demo.com").get(f"/sprints/{sprint}").get_data(as_text=True)
    assert "js/chart.umd.js" in page and "cdnjs" not in page and "cdn.jsdelivr" not in page


def test_chart_library_file_is_served(app):
    resp = app.test_client().get("/static/js/chart.umd.js")
    assert resp.status_code == 200 and b"Chart.js" in resp.data[:300]


def test_chart_script_has_a_fallback_message_and_checks_responses():
    js = open(os.path.join(ROOT, "static", "js", "charts.js")).read()
    assert "showChartError" in js and "response.ok" in js and "typeof Chart === 'undefined'" in js


def test_burndown_note_starts_with_a_capital_letter(world, login, make_sprint):
    sprint = make_sprint(status="active")
    page = login("manager@demo.com").get(f"/sprints/{sprint}").get_data(as_text=True)
    assert "How to read it:</strong> Remaining work" in page
