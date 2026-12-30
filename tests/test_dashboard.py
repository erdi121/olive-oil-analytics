"""Open every page the way Streamlit does and make sure that it draws."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

DASHBOARD = Path(__file__).resolve().parents[1] / "dashboard"
PAGES = ["overview", "quality", "sales", "stock", "data_quality"]


def open_page(name: str) -> AppTest:
    script = f"from views import {name}\n{name}.render()\n"
    return AppTest.from_string(script, default_timeout=30).run()


@pytest.mark.parametrize("name", PAGES)
def test_page_opens_with_an_answer(name):
    page = open_page(name)
    assert not page.exception
    assert len(page.title) == 1 and len(page.title[0].value) > 20


@pytest.mark.parametrize("name", PAGES)
def test_every_chart_is_also_available_as_a_table(name):
    page = open_page(name)
    tables = len(page.dataframe)
    page.toggle(key="as_tables").set_value(True).run()
    assert not page.exception
    assert len(page.dataframe) > tables


@pytest.mark.parametrize("year", [2024, 2025, 2026])
def test_overview_works_for_every_year(year):
    page = open_page("overview")
    page.segmented_control(key="overview_year").set_value(year).run()
    assert not page.exception
    assert str(year) in page.title[0].value or year != 2024


def test_the_stock_scenario_changes_the_headline():
    page = open_page("stock")
    before = page.title[0].value
    page.slider(key="demand_change").set_value(-30).run()
    assert page.title[0].value != before
    assert "lasts until the next harvest" in page.title[0].value
