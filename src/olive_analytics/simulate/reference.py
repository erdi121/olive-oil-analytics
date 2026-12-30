"""Master data of the invented company: groves, tanks, products, customers, prices, costs."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np

from ..config import END, START

# --------------------------------------------------------------------------- groves


@dataclass(frozen=True)
class Variety:
    """An olive variety and how it behaves in the press."""

    name: str
    oil_yield_pct: float
    polyphenols: float
    acidity_offset: float


VARIETIES = {
    v.name: v
    for v in (
        Variety("Kalinjot", 18.9, 430, 0.00),
        Variety("Ulliri i Bardhë i Tiranës", 18.4, 345, 0.01),
        Variety("Kokërrmadhi i Elbasanit", 16.0, 300, 0.04),
        Variety("Frantoio", 17.0, 385, 0.00),
        Variety("Leccino", 15.0, 265, 0.02),
    )
}


@dataclass(frozen=True)
class Grove:
    code: str
    name: str
    area: str
    variety: str
    hectares: float
    trees: int
    planted_year: int
    irrigated: bool
    distance_km: int
    harvest_start: tuple[int, int]  # month, day

    @property
    def expected_kg(self) -> float:
        """Olives in an average year. Irrigated groves carry about 60% more."""
        return self.hectares * (6_900 if self.irrigated else 4_300)


GROVES = [
    Grove("G01", "Kodra e Madhe", "Vlorë", "Kalinjot", 18.0, 2900, 1974, False, 9, (10, 12)),
    Grove("G02", "Bregu i Diellit", "Vlorë", "Kalinjot", 14.5, 2350, 1981, False, 14, (10, 20)),
    Grove("G03", "Gurra", "Vlorë", "Frantoio", 9.0, 2700, 2011, True, 11, (10, 10)),
    Grove("G04", "Lugina", "Vlorë", "Leccino", 7.5, 2300, 2012, True, 17, (10, 9)),
    Grove("G05", "Rrapi", "Himarë", "Kalinjot", 11.0, 1500, 1962, False, 64, (11, 2)),
    Grove("G06", "Shkëmbi i Bardhë", "Himarë", "Kalinjot", 8.5, 1180, 1958, False, 71, (11, 8)),
    Grove("G07", "Përroi", "Sarandë", "Kalinjot", 12.0, 1900, 1979, False, 112, (11, 5)),
    Grove("G08", "Livadhi", "Sarandë", "Frantoio", 10.0, 3000, 2014, True, 118, (10, 24)),
    Grove("G09", "Fusha e Re", "Fier", "Leccino", 12.0, 3700, 2015, True, 38, (10, 14)),
    Grove("G10", "Arat e Poshtme", "Fier", "Frantoio", 11.5, 3500, 2013, True, 44, (10, 18)),
    Grove("G11", "Ura", "Fier", "Kalinjot", 9.5, 1700, 1986, False, 41, (11, 1)),
    Grove("G12", "Kisha e Vjetër", "Berat", "Kalinjot", 10.5, 1650, 1969, False, 76, (11, 6)),
    Grove("G13", "Maja", "Berat", "Ulliri i Bardhë i Tiranës", 9.0, 1500, 1983, False, 82, (11, 12)),
    Grove("G14", "Vreshta", "Berat", "Leccino", 6.5, 2000, 2016, True, 73, (10, 16)),
    Grove("G15", "Burimi", "Elbasan", "Kokërrmadhi i Elbasanit", 10.0, 1550, 1977, False, 121, (11, 3)),
    Grove(
        "G16",
        "Shtegu",
        "Elbasan",
        "Ulliri i Bardhë i Tiranës",
        8.5,
        1400,
        1984,
        False,
        126,
        (11, 15),
    ),
]

# Olive trees carry a heavy crop one year and a light one the next.
SEASON_FACTOR = {"2023/24": 1.06, "2024/25": 0.76, "2025/26": 1.16, "2026/27": 0.80}

# --------------------------------------------------------------------------- cellar

# Extra virgin, early harvest, virgin and lampante oil are never mixed.
TANKS = (
    [(f"T{i:02d}", 20_000, "EV") for i in range(1, 10)]
    + [("T10", 8_000, "EH"), ("T11", 8_000, "EH")]
    + [("T12", 20_000, "V"), ("T13", 20_000, "V"), ("T14", 20_000, "V"), ("T15", 20_000, "L")]
)

# --------------------------------------------------------------------------- products


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    grade: str  # which tank group it is filled from
    pack: str
    litres: float
    carton: int
    packaging_cost_eur: float


PRODUCTS = {
    p.sku: p
    for p in (
        Product("EV-250", "Extra Virgin 250 ml", "EV", "Glass bottle", 0.25, 12, 0.52),
        Product("EV-500", "Extra Virgin 500 ml", "EV", "Glass bottle", 0.50, 12, 0.68),
        Product("EV-750", "Extra Virgin 750 ml", "EV", "Glass bottle", 0.75, 6, 0.82),
        Product("EV-3000", "Extra Virgin 3 l", "EV", "Tin", 3.00, 4, 1.35),
        Product("EV-5000", "Extra Virgin 5 l", "EV", "Tin", 5.00, 4, 1.75),
        Product("EH-500", "Early Harvest 500 ml", "EH", "Glass bottle", 0.50, 6, 1.15),
        Product("V-5000", "Virgin 5 l", "V", "Tin", 5.00, 4, 1.75),
        Product("EV-BULK", "Extra Virgin, bulk", "EV", "Bulk", 1.00, 1, 0.0),
        Product("V-BULK", "Virgin, bulk", "V", "Bulk", 1.00, 1, 0.0),
        Product("L-BULK", "Lampante, bulk", "L", "Bulk", 1.00, 1, 0.0),
    )
}
BOTTLED = [p for p in PRODUCTS.values() if p.pack != "Bulk"]

# List price per unit in EUR, without VAT. A new row replaces the previous price.
PRICE_LIST = {
    date(2023, 10, 1): {
        "EV-250": 3.10,
        "EV-500": 5.10,
        "EV-750": 7.10,
        "EV-3000": 23.50,
        "EV-5000": 36.50,
        "EH-500": 9.20,
        "V-5000": 28.00,
        "EV-BULK": 5.30,
        "V-BULK": 3.90,
        "L-BULK": 2.40,
    },
    date(2024, 2, 1): {
        "EV-250": 3.55,
        "EV-500": 5.90,
        "EV-750": 8.20,
        "EV-3000": 27.50,
        "EV-5000": 43.00,
        "EH-500": 10.20,
        "V-5000": 33.00,
        "EV-BULK": 6.90,
        "V-BULK": 5.10,
        "L-BULK": 3.10,
    },
    date(2025, 3, 1): {
        "EV-250": 3.35,
        "EV-500": 5.50,
        "EV-750": 7.65,
        "EV-3000": 25.50,
        "EV-5000": 39.50,
        "EH-500": 10.20,
        "V-5000": 30.00,
        "EV-BULK": 4.60,
        "V-BULK": 3.50,
        "L-BULK": 2.10,
    },
    date(2026, 2, 1): {
        "EV-250": 3.45,
        "EV-500": 5.65,
        "EV-750": 7.85,
        "EV-3000": 26.20,
        "EV-5000": 40.50,
        "EH-500": 10.60,
        "V-5000": 30.50,
        "EV-BULK": 4.30,
        "V-BULK": 3.30,
        "L-BULK": 1.90,
    },
}


def list_price(sku: str, day: date) -> float:
    """Return the list price in EUR that applies on a day."""
    valid_from = max(d for d in PRICE_LIST if d <= day)
    return PRICE_LIST[valid_from][sku]


# Growing, harvesting and pressing cost per litre of oil. It is high after a light crop
# because the fixed costs are spread over fewer litres.
OIL_COST_EUR_PER_LITRE = {"2023/24": 3.42, "2024/25": 4.38, "2025/26": 3.21, "2026/27": 4.05}

# --------------------------------------------------------------------------- markets


@dataclass(frozen=True)
class Market:
    code: str
    name: str
    currency: str
    freight_eur_per_litre: float
    freight_minimum_eur: float


MARKETS = {
    m.code: m
    for m in (
        Market("AL", "Albania", "ALL", 0.06, 6),
        Market("XK", "Kosovo", "EUR", 0.12, 18),
        Market("MK", "North Macedonia", "EUR", 0.14, 22),
        Market("IT", "Italy", "EUR", 0.20, 48),
        Market("DE", "Germany", "EUR", 0.31, 78),
        Market("AT", "Austria", "EUR", 0.30, 76),
        Market("CH", "Switzerland", "EUR", 0.42, 195),
        Market("GB", "United Kingdom", "EUR", 0.44, 230),
        Market("US", "United States", "USD", 0.70, 380),
        Market("JP", "Japan", "USD", 0.78, 410),
    )
}

# --------------------------------------------------------------------------- customers

TIER_DISCOUNT = {"Standard": 0.0, "Silver": 5.0, "Gold": 9.0, "Contract": 16.0}


@dataclass
class Customer:
    code: str
    name: str
    segment: str
    channel: str
    country: str
    first_day: date
    last_day: date
    size: float
    tiers: list[tuple[date, str]] = field(default_factory=list)

    def tier_on(self, day: date) -> str:
        return [t for valid_from, t in self.tiers if valid_from <= day][-1]


# segment, channel, country, number of customers, share that joins after the start
CUSTOMER_PLAN = [
    ("Supermarket", "Retail", "AL", 14, 0.15),
    ("Delicatessen", "Retail", "AL", 20, 0.25),
    ("Hotel", "HoReCa", "AL", 30, 0.20),
    ("Restaurant", "HoReCa", "AL", 26, 0.20),
    ("Importer", "Export", "XK", 7, 0.30),
    ("Importer", "Export", "MK", 4, 0.40),
    ("Importer", "Export", "IT", 5, 0.40),
    ("Importer", "Export", "DE", 7, 0.45),
    ("Importer", "Export", "AT", 3, 0.40),
    ("Importer", "Export", "CH", 5, 0.50),
    ("Importer", "Export", "GB", 4, 0.50),
    ("Importer", "Export", "US", 3, 0.60),
    ("Importer", "Export", "JP", 2, 1.00),
    ("Web shop", "Online", "AL", 1, 0.0),
    ("Web shop", "Online", "IT", 1, 0.0),
    ("Web shop", "Online", "DE", 1, 0.0),
    ("Web shop", "Online", "AT", 1, 0.0),
    ("Bulk buyer", "Bulk", "IT", 3, 0.0),
]


def build_customers(rng: np.random.Generator) -> list[Customer]:
    """Create neutral, obviously invented customers such as 'Hotel AL-07'."""
    customers: list[Customer] = []
    counters: dict[tuple[str, str], int] = {}
    span = (END - START).days
    for segment, channel, country, count, joins_later in CUSTOMER_PLAN:
        for _ in range(count):
            key = (segment, country)
            counters[key] = counters.get(key, 0) + 1
            first = START
            if rng.random() < joins_later:
                first = START + timedelta(days=int(rng.integers(150, span - 120)))
            if country == "JP":
                first = date(2025, 4, 14) if counters[key] == 1 else date(2026, 3, 2)
            last = END
            if channel not in ("Online", "Bulk") and country != "JP" and rng.random() < 0.09:
                last = first + timedelta(days=int(rng.integers(260, max(261, (END - first).days))))
            name = (
                f"Web shop {MARKETS[country].name}"
                if segment == "Web shop"
                else f"{segment} {country}-{counters[key]:02d}"
            )
            customers.append(
                Customer(
                    code=f"C{len(customers) + 1:03d}",
                    name=name,
                    segment=segment,
                    channel=channel,
                    country=country,
                    first_day=first,
                    last_day=min(last, END),
                    size=float(np.clip(rng.lognormal(0.0, 0.62), 0.25, 4.5)),
                )
            )
    for customer in customers:
        customer.tiers = _tier_history(customer, rng)
    return customers


def _tier_history(customer: Customer, rng: np.random.Generator) -> list[tuple[date, str]]:
    """Discount tiers are reviewed every January, so a customer can move up over time."""
    if customer.channel == "Export":
        return [(START, "Contract")]
    if customer.channel in ("Online", "Bulk"):
        return [(START, "Standard")]
    ladder = ["Standard", "Silver", "Gold"]
    step = 2 if customer.size > 2.2 else 1 if customer.size > 1.15 else 0
    history = [(START, ladder[step])]
    for year in (2024, 2025, 2026):
        review = date(year, 1, 15)
        if review <= customer.first_day or step == 2:
            continue
        if rng.random() < 0.10 + 0.10 * customer.size:
            step += 1
            history.append((review, ladder[step]))
    return history


# --------------------------------------------------------------------------- currency


def fx_rates() -> list[tuple[date, str, float]]:
    """Monthly units of foreign currency per EUR. Illustrative values, not official rates."""
    rates = []
    month, i = date(START.year, START.month, 1), 0
    while month <= END:
        lek = 97.2 + 7.8 * np.exp(-i / 11) + 0.45 * np.sin(i / 2.3)
        usd = 1.09 + 0.045 * np.sin(i / 6.5 + 0.4) + 0.0011 * i
        rates.append((month, "ALL", round(float(lek), 2)))
        rates.append((month, "USD", round(float(usd), 4)))
        rates.append((month, "EUR", 1.0))
        month = (month.replace(day=28) + timedelta(days=5)).replace(day=1)
        i += 1
    return rates
