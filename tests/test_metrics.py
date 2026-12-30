"""The figures on the dashboard, tested without starting it."""

from __future__ import annotations

from datetime import date

import metrics
import pytest


@pytest.mark.parametrize("year", [2025, 2026])
def test_price_volume_mix_explains_the_whole_change(year):
    bridge = metrics.price_volume_mix(metrics.period(year))
    steps = bridge["volume"] + bridge["mix"] + bridge["price"]
    assert bridge["before"] + steps == pytest.approx(bridge["after"], abs=0.01)


def test_a_running_year_is_compared_with_the_same_months():
    p = metrics.period(2026)
    assert (p.start, p.end) == (date(2026, 1, 1), date(2026, 11, 30))
    assert (p.previous.start, p.previous.end) == (date(2025, 1, 1), date(2025, 11, 30))
    assert not p.is_complete and metrics.period(2025).is_complete


def test_the_same_net_sales_everywhere():
    p = metrics.period(2025)
    total = metrics.kpis(p).net_sales
    assert metrics.monthly_sales(2025).this_year.sum() == pytest.approx(total)
    assert metrics.sales_by_channel(p).this_year.sum() == pytest.approx(total)
    assert metrics.price_volume_mix(p)["after"] == pytest.approx(total)


def test_costs_and_margin_add_up_to_100():
    split = metrics.cost_split(metrics.period(2026))
    parts = split[["oil", "packaging", "freight", "margin"]].sum(axis=1)
    assert parts.tolist() == pytest.approx([100] * len(split), abs=0.05)


def test_the_bars_of_the_order_size_chart_hold_every_order():
    assert metrics.margin_by_order_size().orders.sum() == len(metrics.far_orders())


def test_more_demand_empties_the_cellar_sooner():
    dates = [metrics.run_out_date(metrics.stock_outlook(demand_change_pct=change)) for change in (0, 10, 30)]
    assert dates == sorted(dates, reverse=True) and len(set(dates)) == 3


def test_a_much_lower_demand_leaves_oil_for_the_next_season():
    assert metrics.run_out_date(metrics.stock_outlook(demand_change_pct=-30)) is None


def test_the_run_out_day_lies_in_the_month_the_stock_turns_negative():
    outlook = metrics.stock_outlook()
    first_negative = outlook[outlook.stock < 0].iloc[0]
    day = metrics.run_out_date(outlook)
    assert (day.year, day.month) == (
        first_negative.month_start.year,
        first_negative.month_start.month,
    )


def test_every_sold_litre_is_followed_back_to_a_grove():
    p = metrics.period(2026)
    invoiced = metrics.scalar(
        "select sum(net_sales_eur) from fct_sales "
        "where document_type = 'Invoice' and invoice_date between $1 and $2",
        p.start,
        p.end,
    )
    assert metrics.grove_sales(p).net_sales.sum() == pytest.approx(invoiced, rel=2e-4)
