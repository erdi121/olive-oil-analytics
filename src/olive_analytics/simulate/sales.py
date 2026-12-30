"""Customer demand, turned into invoices and credit notes."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np

from ..config import END, START
from .reference import (
    MARKETS,
    PRODUCTS,
    TIER_DISCOUNT,
    Customer,
    list_price,
)

FIRST_SALES_DAY = date(2023, 11, 6)
VIRGIN_TIN_DISCONTINUED = date(2026, 3, 1)

ORDERS_PER_WEEK = {
    "Supermarket": 0.85,
    "Delicatessen": 0.42,
    "Hotel": 0.46,
    "Restaurant": 0.42,
    "Importer": 0.19,
    "Web shop": 1.0,
}

SEASONALITY = {
    #           Jan   Feb   Mar   Apr   May   Jun   Jul   Aug   Sep   Oct   Nov   Dec
    "Retail": [0.84, 0.82, 0.88, 0.93, 0.95, 0.97, 0.98, 0.99, 0.95, 1.05, 1.24, 1.40],
    "HoReCa": [0.42, 0.42, 0.60, 0.85, 1.12, 1.52, 1.90, 1.95, 1.38, 0.80, 0.50, 0.54],
    "Export": [0.74, 0.82, 1.02, 1.08, 1.06, 0.98, 0.80, 0.62, 1.02, 1.20, 1.38, 1.28],
    "Online": [0.72, 0.70, 0.80, 0.86, 0.88, 0.80, 0.78, 0.80, 0.92, 1.12, 1.70, 1.92],
}

YEARLY_GROWTH = {"Retail": 0.02, "HoReCa": 0.03, "Export": 0.12, "Online": 0.20}

BASKET = {
    "Retail": {"EV-250": 15, "EV-500": 30, "EV-750": 30, "EV-3000": 10, "EV-5000": 9, "EH-500": 6},
    "HoReCa": {"EV-250": 20, "EV-500": 5, "EV-750": 11, "EV-3000": 9, "EV-5000": 29, "V-5000": 26},
    "Export": {"EV-250": 12, "EV-500": 33, "EV-750": 25, "EV-3000": 10, "EV-5000": 5, "EH-500": 15},
    "Online": {"EV-500": 25, "EV-750": 19, "EV-3000": 21, "EV-5000": 20, "EH-500": 15},
}

CARTONS_PER_LINE = {"Retail": 1.75, "HoReCa": 1.15, "Export": 5.6, "Online": 1.5}


@dataclass
class Line:
    sku: str
    ordered: int
    units: int = 0  # units shipped and invoiced
    unit_price: float = 0.0
    discount_pct: float = 0.0
    net_amount: float = 0.0


@dataclass
class Order:
    customer: Customer
    day: date
    lines: list[Line]
    number: str = ""
    currency: str = "EUR"
    freight_eur: float = 0.0
    lots: list[tuple[str, str, int]] = field(default_factory=list)  # sku, lot, units

    @property
    def litres(self) -> float:
        return sum(PRODUCTS[line.sku].litres * line.units for line in self.lines)


def build_demand(customers: list[Customer], rng: np.random.Generator) -> list[Order]:
    """Create what customers would like to buy. The cellar later decides what can be shipped."""
    orders: list[Order] = []
    day = FIRST_SALES_DAY
    while day <= END:
        if day.weekday() < 5:
            for customer in customers:
                if customer.channel == "Bulk" or not customer.first_day <= day <= customer.last_day:
                    continue
                if _orders_today(customer, day, rng):
                    lines = _basket(customer, day, rng)
                    if lines:
                        orders.append(Order(customer, day, lines))
        day += timedelta(days=1)
    return orders


def _orders_today(customer: Customer, day: date, rng: np.random.Generator) -> bool:
    if customer.segment == "Web shop":  # one collective invoice per week
        return day.weekday() == 0
    rate = ORDERS_PER_WEEK[customer.segment] / 5
    rate *= SEASONALITY[customer.channel][day.month - 1]
    rate *= 0.75 + 0.25 * customer.size
    return bool(rng.random() < rate)


def _basket(customer: Customer, day: date, rng: np.random.Generator) -> list[Line]:
    weights = dict(BASKET[customer.channel])
    if day >= VIRGIN_TIN_DISCONTINUED and "V-5000" in weights:
        weights["EV-5000"] += weights.pop("V-5000")
    skus = list(weights)
    shares = np.array([weights[s] for s in skus], dtype=float)
    count = min(len(skus), 1 + int(rng.poisson(1.3 if customer.channel != "Online" else 3.0)))
    chosen = rng.choice(len(skus), size=count, replace=False, p=shares / shares.sum())

    years = (day - START).days / 365.25
    level = (1 + YEARLY_GROWTH[customer.channel]) ** years
    if customer.channel == "Retail":
        # Planted effect 3: shops buy less after the price increase of February 2024.
        level *= 0.93 if date(2024, 2, 1) <= day < date(2025, 3, 1) else 1.0
    if customer.segment == "Web shop":
        level *= SEASONALITY["Online"][day.month - 1]
        level *= {"AL": 2.1, "IT": 0.8, "DE": 1.5, "AT": 0.7}[customer.country]
    else:
        level *= customer.size

    lines = []
    for i in sorted(chosen):
        product = PRODUCTS[skus[i]]
        cartons = CARTONS_PER_LINE[customer.channel] * level * rng.lognormal(0, 0.55)
        if product.litres >= 3:
            cartons *= 0.75
        units = max(1, round(cartons)) * product.carton
        if customer.segment == "Web shop":
            units = max(1, round(cartons * product.carton))
        lines.append(Line(product.sku, ordered=units))
    return lines


def price_order(order: Order, fx: dict[tuple[date, str], float], rng: np.random.Generator) -> None:
    """Fill in currency, prices, discounts, amounts and the freight cost of an order."""
    market = MARKETS[order.customer.country]
    order.currency = market.currency
    rate = fx[(order.day.replace(day=1), order.currency)]
    tier = TIER_DISCOUNT[order.customer.tier_on(order.day)]
    promo = float(rng.choice([0, 0, 0, 0, 2, 3])) if order.customer.channel != "Bulk" else 0.0
    for line in order.lines:
        price = list_price(line.sku, order.day) * rate
        line.unit_price = float(round(price / 5) * 5) if order.currency == "ALL" else round(price, 2)
        line.discount_pct = tier + promo
        line.net_amount = round(line.units * line.unit_price * (1 - line.discount_pct / 100), 2)
    order.freight_eur = _freight(order, rng)


def _freight(order: Order, rng: np.random.Generator) -> float:
    """Freight is paid by the producer. Bulk buyers collect the oil themselves."""
    if order.customer.channel == "Bulk":
        return 0.0
    market = MARKETS[order.customer.country]
    if order.customer.channel == "Online":
        parcels = max(1.0, order.litres / 4)
        return round(parcels * (2.6 if market.code == "AL" else 7.4), 2)
    # Planted effect 4: the minimum charge makes small orders to far markets loss-making.
    cost = max(market.freight_minimum_eur, market.freight_eur_per_litre * order.litres)
    return round(cost * rng.uniform(0.95, 1.08), 2)
