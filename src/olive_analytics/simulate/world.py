"""Run the company day by day and return its records as tables."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from math import ceil

import numpy as np

from ..config import END, SEED, START, crop_year
from .cellar import Cellar
from .harvest import Batch, Delivery, build_batches, build_deliveries
from .reference import BOTTLED, PRODUCTS, Customer, build_customers, fx_rates
from .sales import FIRST_SALES_DAY, Line, Order, build_demand, price_order


@dataclass
class CreditNote:
    number: str
    day: date
    order: Order
    line_no: int
    units: int
    amount: float


@dataclass
class World:
    """Everything that happened, before it is written to source files."""

    deliveries: list[Delivery]
    batches: list[Batch]
    customers: list[Customer]
    cellar: Cellar
    orders: list[Order] = field(default_factory=list)
    credit_notes: list[CreditNote] = field(default_factory=list)
    stock_counts: list[tuple[date, str, str, float]] = field(default_factory=list)
    fx: list[tuple[date, str, float]] = field(default_factory=list)


def simulate(seed: int = SEED) -> World:
    # One random stream per topic, so a change in one part does not reshuffle the others.
    streams = [np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(6)]
    harvest_rng, press_rng, customer_rng, demand_rng, price_rng, cellar_rng = streams

    deliveries = build_deliveries(harvest_rng)
    batches = build_batches(deliveries, press_rng)
    pressed = {d.number for b in batches for d in b.deliveries}
    deliveries = [d for d in deliveries if d.number in pressed or d.received_at.date() <= END]
    customers = build_customers(customer_rng)
    world = World(deliveries, batches, customers, Cellar(), fx=fx_rates())

    fx = {(month, currency): rate for month, currency, rate in world.fx}
    demand = _group_by_day(build_demand(customers, demand_rng))
    needs = _daily_needs(demand)
    fills: dict[date, list[Batch]] = defaultdict(list)
    for batch in batches:
        fills[batch.finished_at.date()].append(batch)

    day = START
    while day <= END:
        _run_day(world, day, fills[day], demand.get(day, []), needs, fx, price_rng, cellar_rng)
        day += timedelta(days=1)

    _number_invoices(world)
    _add_credit_notes(world, cellar_rng)
    world.cellar.movements.sort(key=lambda m: m.at)
    return world


def _run_day(world, day, fills, orders, needs, fx, price_rng, cellar_rng) -> None:
    """Morning fills, then cellar work, then bottling, then shipping, then evening fills."""
    cellar = world.cellar
    season = crop_year(day)
    ten = datetime(day.year, day.month, day.day, 10)
    for batch in (b for b in fills if b.finished_at < ten):
        cellar.fill(batch.number, batch.oil_litres, batch.tank_group, season, batch.finished_at)

    if (day.month, day.day) == (2, 24):
        _rack_tanks(cellar, ten - timedelta(hours=1), cellar_rng)
    if (day.month, day.day) == (9, 22):
        _merge_leftovers(cellar, ten - timedelta(hours=1))
    if day.weekday() < 4 and day >= FIRST_SALES_DAY - timedelta(days=6):
        # Bottling ends before the next batch arrives, so the movements stay in order of time.
        next_fill = min((b.finished_at for b in fills if b.finished_at >= ten), default=None)
        free = (next_fill - ten) / 10 if next_fill else timedelta(minutes=9)
        pace = min(free, timedelta(minutes=9))
        _bottle_what_is_needed(cellar, day, ten, pace, needs, cellar_rng)
    if day.weekday() == 2 and day.month in (2, 5, 6, 7, 8, 9):
        _sell_surplus_in_bulk(world, day, ten + timedelta(hours=4), needs, fx, price_rng)

    for order in orders:
        _ship(cellar, order)
        if order.lots:
            price_order(order, fx, price_rng)
            world.orders.append(order)

    for batch in (b for b in fills if b.finished_at >= ten):
        cellar.fill(batch.number, batch.oil_litres, batch.tank_group, season, batch.finished_at)
    if (day + timedelta(days=1)).day == 1:
        _count_stock(world, day, cellar_rng)


# --------------------------------------------------------------------------- cellar work


def _rack_tanks(cellar: Cellar, at: datetime, rng: np.random.Generator) -> None:
    """Oil is taken off its sediment once a year, which costs about half a percent."""
    for i, tank in enumerate(t for t in cellar.tanks.values() if t.volume > 100):
        loss = round(tank.volume * rng.uniform(0.003, 0.007))
        cellar.lose(tank, loss, at + timedelta(minutes=3 * i))


def _merge_leftovers(cellar: Cellar, at: datetime) -> None:
    """Before the new harvest, half-empty tanks are merged to make room."""
    for group in ("EV", "V"):
        tanks = [t for t in cellar.tanks.values() if t.group == group and t.volume > 0]
        tanks.sort(key=lambda t: t.volume, reverse=True)
        step = 0
        while len(tanks) > 1 and tanks[-1].volume <= tanks[0].room:
            source = tanks.pop()
            cellar.transfer(source.code, tanks[0].code, source.volume, at + timedelta(minutes=step))
            step += 6


def _daily_needs(demand: dict[date, list[Order]]) -> dict[str, np.ndarray]:
    """Units wanted per product and day, used by the bottling plan."""
    days = (END - START).days + 60
    needs = {p.sku: np.zeros(days) for p in BOTTLED}
    for day, orders in demand.items():
        for order in orders:
            for line in order.lines:
                needs[line.sku][(day - START).days] += line.ordered
    return needs


def _needed(needs: dict[str, np.ndarray], sku: str, day: date, days: int) -> float:
    first = (day - START).days
    window = needs[sku][first : first + days]
    # The plan does not know orders after the end of the data, so it repeats the last weeks.
    missing = max(0, first + days - ((END - START).days + 1))
    if missing:
        recent = needs[sku][(END - START).days - 41 : (END - START).days + 1].mean()
        return float(window.sum() + missing * recent)
    return float(window.sum())


def _bottle_what_is_needed(cellar, day, at, pace, needs, rng) -> None:
    """Refill a product when less than two weeks of sales are left. Fill for six weeks."""
    slot = 0
    for product in BOTTLED:
        stock = cellar.units_in_stock(product.sku)
        if stock >= _needed(needs, product.sku, day, 14):
            continue
        target = _needed(needs, product.sku, day, 42) * rng.uniform(0.95, 1.15) - stock
        pack = product.carton * (10 if product.litres < 1 else 5)
        while target > 0:
            tank = cellar.tank_to_bottle(product.grade)
            if tank is None:
                break
            most = int(tank.volume // product.litres)
            units = min(ceil(target / pack) * pack, most, 2_400)
            if units < product.carton:
                break
            cellar.bottle(product.sku, units, tank, (at + slot * pace).replace(second=0, microsecond=0))
            slot += 1
            target -= units


def _sell_surplus_in_bulk(world, day, at, needs, fx, rng) -> None:
    """Oil that will not be bottled before the next harvest is sold by the tanker load."""
    cellar = world.cellar
    until_november = max(20, (date(day.year, 11, 10) - day).days)
    buyers = [c for c in world.customers if c.channel == "Bulk"]
    for group, sku in (("EV", "EV-BULK"), ("V", "V-BULK"), ("L", "L-BULK")):
        wanted = sum(
            _needed(needs, p.sku, day, until_november) * p.litres for p in BOTTLED if p.grade == group
        )
        if group == "EV" and day.month < 5:
            continue
        reserve = 9_000 if group == "EV" else 1_500 if group == "V" else 0
        surplus = cellar.group_volume(group) - wanted * 1.05 - reserve
        load = 6_000 if group == "EV" else 3_000 if group == "V" else 1_000
        tank = cellar.tank_to_bottle(group)
        if surplus < load or tank is None:
            continue
        litres = int(min(surplus, tank.volume, 12_000))
        if litres < 500:
            continue
        lot = cellar.bottle(sku, litres, tank, at)
        order = Order(buyers[int(rng.integers(len(buyers)))], day, [Line(sku, litres, litres)])
        cellar.ship(sku, litres)
        order.lots = [(sku, lot.code, litres)]
        price_order(order, fx, rng)
        world.orders.append(order)


def _count_stock(world: World, day: date, rng: np.random.Generator) -> None:
    """At month end the cellar is measured by hand, so counts differ a little from the books."""
    for tank in world.cellar.tanks.values():
        measured = round(tank.volume * rng.normal(1, 0.0012)) if tank.volume > 0 else 0
        world.stock_counts.append((day, "Tank", tank.code, measured))
    for product in BOTTLED:
        units = world.cellar.units_in_stock(product.sku)
        world.stock_counts.append((day, "Bottled", product.sku, units))


# --------------------------------------------------------------------------- orders


def _group_by_day(orders: list[Order]) -> dict[date, list[Order]]:
    by_day: dict[date, list[Order]] = defaultdict(list)
    for order in orders:
        by_day[order.day].append(order)
    return by_day


def _ship(cellar: Cellar, order: Order) -> None:
    """Ship what is in stock. A line that cannot be filled stays on the invoice with fewer units."""
    for line in order.lines:
        parts = cellar.ship(line.sku, line.ordered)
        line.units = sum(units for _, units in parts)
        order.lots += [(line.sku, lot, units) for lot, units in parts]


def _number_invoices(world: World) -> None:
    counters: dict[int, int] = {}
    for order in world.orders:
        counters[order.day.year] = counters.get(order.day.year, 0) + 1
        order.number = f"F-{order.day.year}-{counters[order.day.year]:05d}"


def _add_credit_notes(world: World, rng: np.random.Generator) -> None:
    """About one line in a hundred is partly returned, mostly because of broken bottles."""
    notes = []
    for order in world.orders:
        for line_no, line in enumerate(order.lines, start=1):
            if PRODUCTS[line.sku].pack == "Bulk" or line.units == 0 or rng.random() > 0.011:
                continue
            day = order.day + timedelta(days=int(rng.integers(5, 22)))
            units = max(1, round(line.units * rng.uniform(0.05, 0.35)))
            if day <= END:
                amount = round(line.net_amount / line.units * units, 2)
                notes.append(CreditNote("", day, order, line_no, units, amount))
    notes.sort(key=lambda n: (n.day, n.order.number, n.line_no))
    counters: dict[int, int] = {}
    for note in notes:
        counters[note.day.year] = counters.get(note.day.year, 0) + 1
        note.number = f"KN-{note.day.year}-{counters[note.day.year]:04d}"
    world.credit_notes = notes
