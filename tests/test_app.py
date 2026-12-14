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
    return ok(AppTest.from_file(str(APP / "pages" / f"{name}.py"), default_timeout=240).run())


def choose(page, value):
    """Select an option of the page's main segmented control."""
    return ok(page.segmented_control[0].set_value(value).run())


def text(page):
    return " ".join(str(m.value) for m in [*page.markdown, *page.success, *page.warning, *page.info])


def test_main_opens():
    ok(AppTest.from_file(str(APP / "main.py"), default_timeout=240).run())


def test_overview():
    page = open_page("overview")
    assert [m.value for m in page.metric][:2] == ["5,078,345", "515,088"]


def test_explorer_accounts():
    page = open_page("explorer")
    ok(page.text_input(key="explore_text").set_value("8000EBD30").run())
    assert "number 8000EBD30" in text(page)
    ok(page.text_input(key="explore_text").set_value("80A7FD400").run())   # used at two banks
    assert len(page.selectbox(key="explore_match").options) == 2
    ok(page.text_input(key="explore_text").set_value("nothing").run())
    assert "No account found" in text(page)


def test_explorer_very_large_account():
    page = open_page("explorer")
    ok(page.selectbox(key="explore_example").select("Very large account").run())
    assert "Account 515073" in text(page)


def test_explorer_path():
    page = choose(open_page("explorer"), "Path between two accounts")
    assert "Fewest transfers: 9" in text(page)
    ok(page.number_input[1].set_value(227609).run())
    assert "same account" in text(page)


@pytest.mark.parametrize("name", ["BFS", "DFS", "Kosaraju", "Cycle search", "Sliding window", "Min-heap (top-k)"])
def test_algorithms(name):
    page = choose(open_page("algorithms"), name)
    if page.button:
        ok(page.button[0].click().run())
    assert any(m.label == "Running time" for m in page.metric)


@pytest.mark.parametrize("name", ["Cycles", "Fan-in and fan-out", "Chains", "Connected groups"])
def test_patterns(name):
    page = choose(open_page("patterns"), name)
    if name == "Cycles":
        assert "**56** cycles, **31**" in text(page)
        ok(page.toggle[0].set_value(True).run())
        assert "**31** cycles, **31**" in text(page)
    if name == "Fan-in and fan-out":
        ok(page.radio[0].set_value("Fan-in (is paid by many)").run())
        ok(page.slider[0].set_range(10, 60).run())


def test_performance():
    page = open_page("performance")
    assert "from 0.01 to 0.51" in text(page)
    ok(page.radio[0].set_value("IBM data").run())


def test_accounts():
    page = open_page("accounts")
    assert "received from 545 accounts" in text(page)
    ok(page.toggle[0].set_value(True).run())
    ok(page.text_input[0].set_value("abc").run())
    assert "Enter an account ID" in text(page)
