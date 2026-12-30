"""The warehouse only sees messy files. It must still arrive at what really happened."""

from __future__ import annotations

import pytest


def value(con, sql: str):
    return con.execute(sql).fetchone()[0]


def test_every_planted_problem_is_found(warehouse, raw_files):
    _, planted = raw_files
    found = dict(warehouse.execute("select check_name, rows_affected from marts.dq_corrections").fetchall())
    assert found == dict(planted)


def test_net_sales_equal_the_truth(warehouse, world):
    rate = {(month, currency): r for month, currency, r in world.fx}
    truth = sum(
        line.net_amount / rate[(order.day.replace(day=1), order.currency)]
        for order in world.orders
        for line in order.lines
    )
    truth -= sum(
        note.amount / rate[(note.day.replace(day=1), note.order.currency)] for note in world.credit_notes
    )
    assert value(warehouse, "select sum(net_sales_eur) from marts.fct_sales") == pytest.approx(
        truth, rel=1e-5
    )


def test_every_invoice_line_arrives_once(warehouse, world):
    truth = sum(len(order.lines) for order in world.orders) + len(world.credit_notes)
    assert value(warehouse, "select count(*) from marts.fct_sales") == truth


def test_weights_typed_in_tonnes_are_restored(warehouse, world):
    truth = {d.number: d.net_kg for d in world.deliveries}
    rows = warehouse.execute("select delivery_no, net_kg from marts.fct_deliveries").fetchall()
    assert dict(rows) == truth


def test_acidity_typed_without_the_point_is_restored(warehouse, world):
    truth = {b.number: b.acidity_pct for b in world.batches}
    rows = warehouse.execute(
        "select batch_no, acidity_pct from marts.fct_batches where acidity_pct is not null"
    ).fetchall()
    assert len(rows) > 600
    for batch, acidity in rows:
        assert acidity == pytest.approx(truth[batch], abs=0.001), batch


def test_waiting_time_matches_the_truth(warehouse, world):
    truth = {
        d.number: (b.started_at - d.harvested_at).total_seconds() / 3600
        for b in world.batches
        for d in b.deliveries
    }
    rows = warehouse.execute(
        "select delivery_no, hours_to_press from marts.fct_deliveries where hours_to_press is not null"
    ).fetchall()
    for delivery, hours in rows:
        assert hours == pytest.approx(truth[delivery], abs=0.06), delivery


def test_the_tier_of_the_invoice_date_is_used(warehouse, world):
    truth = {order.number: order.customer.tier_on(order.day) for order in world.orders}
    rows = warehouse.execute(
        "select distinct invoice_no, tier from marts.fct_sales "
        "inner join marts.dim_customer using (customer_key) where document_type = 'Invoice'"
    ).fetchall()
    assert dict(rows) == truth


def test_book_stock_matches_the_cellar(warehouse, world):
    truth = sum(t.volume for t in world.cellar.tanks.values())
    book = value(
        warehouse,
        "select sum(book_litres) from marts.fct_stock_month_end where stock_type = 'Tank' "
        "and counted_on = (select max(counted_on) from marts.fct_stock_month_end)",
    )
    assert book == pytest.approx(truth, abs=1)
