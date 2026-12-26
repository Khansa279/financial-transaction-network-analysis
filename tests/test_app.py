"""Open every page of the app with the real data and use its main controls."""
import pytest

from tests.conftest import PROCESSED

if not (PROCESSED / "account_indicators.parquet").exists():
    pytest.skip("processed data not built", allow_module_level=True)

from streamlit.testing.v1 import AppTest

APP = PROCESSED.parents[1] / "app"


def ok(page):
    assert not page.exception, page.exception
    return page


def open_page(name):
    return ok(AppTest.from_file(str(APP / "views" / f"{name}.py"), default_timeout=300).run())


def text(page):
    return " ".join(str(m.value) for m in [*page.markdown, *page.caption, *page.success, *page.warning, *page.info])


def metric(page, label):
    return next(m.value for m in page.metric if m.label == label)


def test_main_opens():
    ok(AppTest.from_file(str(APP / "main.py"), default_timeout=300).run())


def test_overview():
    page = open_page("overview")
    assert [m.value for m in page.metric] == ["5,078,345", "515,088", "5,177", "370"]
    assert "3,209 inside the 370 known attempts + 1,968 with no pattern type" in " ".join(
        str(h.proto.body) for h in page.get("html"))


def test_explorer_accounts():
    page = open_page("explorer")
    ok(page.text_input(key="explore_text").set_value("8000EBD30").run())
    assert any("8000EBD30" in str(h.proto.body) for h in page.get("html"))
    ok(page.text_input(key="explore_text").set_value("80A7FD400").run())   # used at two banks
    assert len(page.selectbox(key="explore_match").options) == 2
    ok(page.text_input(key="explore_text").set_value("nothing").run())
    assert "No account found" in text(page)


def test_explorer_very_large_account():
    page = open_page("explorer")
    ok(page.selectbox(key="explore_example").select_index(2).run())
    assert metric(page, "Sent") == "168,672"


def test_explorer_views():
    page = open_page("explorer")
    ok(page.segmented_control(key="explore_view").set_value("Reachability").run())
    assert metric(page, "Reachable accounts")
    page.text_input(key="explore_text").set_value("227609")
    ok(page.segmented_control(key="explore_view").set_value("Shortest path").run())
    assert metric(page, "Fewest transfers (BFS)") == "9"
    ok(page.number_input(key="explore_to").set_value(227609).run())
    assert "same account" in text(page)


@pytest.mark.parametrize("name", ["BFS", "DFS", "Kosaraju SCC", "Cycle search", "Sliding window", "Min-heap top-k"])
def test_lab_runs(name):
    page = open_page("algorithms")
    ok(page.selectbox(key="lab_algorithm").set_value(name).run())
    run = next(b for b in page.button if b.label.startswith("Run") and b.key.startswith("lab_"))
    ok(run.click().run())
    labels = {m.label for m in page.metric}
    assert labels & {"Measured time", "Search time"}


def test_lab_time_window():
    page = open_page("algorithms")
    ok(page.radio(key="lab_bfs_scope").set_value("Time window").run())
    ok(page.button(key="lab_bfs_run").click().run())
    assert metric(page, "Measured time")


def test_lab_comparisons():
    page = open_page("algorithms")
    ok(page.button(key="cmp_trav_run").click().run())
    assert "Both visited the same set of accounts" in text(page)
    ok(page.selectbox(key="lab_comparison").set_value("Min-heap vs full sort · top-k selection").run())
    ok(page.button(key="cmp_heap_run").click().run())
    assert "Identical results" in text(page)
    ok(page.selectbox(key="lab_comparison").set_value("Cycle search · effect of the length limit k").run())


@pytest.mark.parametrize("name", ["Cycles", "Fan-in / fan-out", "Chains", "Strongly connected groups"])
def test_patterns(name):
    page = open_page("patterns")
    ok(page.segmented_control(key="pattern_section").set_value(name).run())
    if name == "Cycles":
        assert metric(page, "Time-ordered cycles (3+)") == "172"
        assert "56 cycles" in text(page)
        ok(page.multiselect(key="cyc_kinds").set_value(["exact transactions"]).run())
        assert "5 cycles · 5 exact" in text(page)
    if name == "Fan-in / fan-out":
        ok(page.radio(key="fan_dir").set_value("Fan-in (is paid by many)").run())
        ok(page.slider(key="fan_range").set_range(10, 60).run())


def test_performance():
    page = open_page("performance")
    ok(page.radio(key="perf_source").set_value("IBM network (first n transactions)").run())
    ok(page.selectbox(key="perf_theory_alg").set_value("DFS").run())


def test_accounts():
    page = open_page("accounts")
    ok(page.toggle(key="inv_hide").set_value(True).run())
    ok(page.text_input(key="inv_text").set_value("515073").run())
    assert any(">1 of 515,088<" in str(h.proto.body) for h in page.get("html"))
    assert "Received from 545 accounts within 96 h" in text(page)
    ok(page.text_input(key="inv_text").set_value("abc").run())
    assert "No account found" in text(page)
