"""Write the source files, with the kind of problems real exports have.

The production system writes clean ISO files. The accounting program exports one sales file
per month: Albanian headers and decimal commas until June 2025, then English headers and
decimal points after an upgrade.

Every problem planted here is counted in `tests/answer_key.json`, and the tests check that
the pipeline finds exactly that many.
"""

from __future__ import annotations

import csv
import json
import shutil
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from ..config import RAW_DIR, ROOT, SEED
from .reference import GROVES, OIL_COST_EUR_PER_LITRE, PRICE_LIST, PRODUCTS, TANKS
from .world import World

ACCOUNTING_UPGRADE = date(2025, 7, 1)
ANSWER_KEY = ROOT / "tests" / "answer_key.json"

COUNTRY_ALBANIAN = {
    "AL": "Shqipëri",
    "XK": "Kosovë",
    "MK": "Maqedonia e Veriut",
    "IT": "Itali",
    "DE": "Gjermani",
    "AT": "Austri",
    "CH": "Zvicër",
    "GB": "Mbretëria e Bashkuar",
    "US": "SHBA",
    "JP": "Japoni",
}
COUNTRY_ENGLISH = {
    "AL": "Albania",
    "XK": "Kosovo",
    "MK": "North Macedonia",
    "IT": "Italy",
    "DE": "Germany",
    "AT": "Austria",
    "CH": "Switzerland",
    "GB": "United Kingdom",
    "US": "United States",
    "JP": "Japan",
}
STANDARD_COUNTRY_NAMES = {*COUNTRY_ALBANIAN.values(), *COUNTRY_ENGLISH.values()}
COUNTRY_VARIANTS = {
    "AL": ["AL", "Shqiperi", "ALBANIA"],
    "XK": ["XK", "Kosova", "KOSOVO"],
    "MK": ["MK", "Maqedoni"],
    "IT": ["IT", "Italia", "ITALY"],
    "DE": ["DE", "Gjermania", "GERMANY"],
    "AT": ["AT", "Austria"],
    "CH": ["CH", "Zvicer"],
    "GB": ["UK", "Angli"],
    "US": ["USA", "US"],
    "JP": ["JP", "Japonia"],
}

SALES_HEADER_OLD = [
    "Nr. fature",
    "Rreshti",
    "Data",
    "Kodi i klientit",
    "Klienti",
    "Shteti",
    "Kodi i artikullit",
    "Sasia e porositur",
    "Sasia",
    "Çmimi",
    "Zbritja %",
    "Vlera pa TVSH",
    "Monedha",
]
SALES_HEADER_NEW = [
    "invoice_no",
    "line_no",
    "invoice_date",
    "customer_code",
    "customer_name",
    "country",
    "item_code",
    "qty_ordered",
    "qty",
    "unit_price",
    "discount_pct",
    "net_amount",
    "currency",
]


def write_raw_files(world: World, target: Path = RAW_DIR, answer_key: Path = ANSWER_KEY) -> dict[str, int]:
    rng = np.random.default_rng(SEED + 1)
    if target.exists():
        shutil.rmtree(target)
    problems: dict[str, int] = defaultdict(int)
    _write_production(world, target / "production", rng, problems)
    _write_reference(world, target / "reference")
    _write_sales(world, target / "sales", rng, problems)
    _write_freight(world, target / "freight")
    answer_key.write_text(json.dumps(dict(sorted(problems.items())), indent=2) + "\n")
    return problems


def _write(path: Path, header: list[str], rows, delimiter: str = ",", bom: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig" if bom else "utf-8") as file:
        writer = csv.writer(file, delimiter=delimiter, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


# --------------------------------------------------------------------------- production


def _write_production(world: World, target: Path, rng, problems) -> None:
    _write(
        target / "groves.csv",
        [
            "grove_code",
            "name",
            "area",
            "variety",
            "hectares",
            "trees",
            "planted_year",
            "irrigated",
            "distance_km",
        ],
        [
            (
                g.code,
                g.name,
                g.area,
                g.variety,
                g.hectares,
                g.trees,
                g.planted_year,
                str(g.irrigated).lower(),
                g.distance_km,
            )
            for g in GROVES
        ],
    )
    _write(target / "tanks.csv", ["tank_code", "capacity_litres", "oil_group"], TANKS)
    _write(
        target / "products.csv",
        [
            "sku",
            "name",
            "oil_group",
            "pack",
            "litres_per_unit",
            "units_per_carton",
            "packaging_cost_eur",
        ],
        [
            (p.sku, p.name, p.grade, p.pack, p.litres, p.carton, p.packaging_cost_eur)
            for p in PRODUCTS.values()
        ],
    )

    in_tonnes = set(rng.choice(len(world.deliveries), size=6, replace=False).tolist())
    wrong_day = set(rng.choice(len(world.deliveries), size=4, replace=False).tolist()) - in_tonnes
    problems["deliveries_weighed_in_tonnes"] = len(in_tonnes)
    problems["deliveries_with_impossible_harvest_time"] = len(wrong_day)
    rows = []
    for i, d in enumerate(world.deliveries):
        weight = d.net_kg / 1000 if i in in_tonnes else d.net_kg
        harvested = d.harvested_at + timedelta(days=1 if i in wrong_day else 0)
        rows.append(
            (
                d.number,
                d.grove.code,
                harvested.isoformat(" ", "minutes"),
                d.received_at.isoformat(" ", "minutes"),
                weight,
            )
        )
    _write(
        target / "deliveries.csv",
        ["delivery_no", "grove_code", "harvested_at", "received_at", "net_weight"],
        rows,
    )

    _write(
        target / "batches.csv",
        [
            "batch_no",
            "started_at",
            "finished_at",
            "malaxing_temp_c",
            "malaxing_minutes",
            "oil_litres",
        ],
        [
            (
                b.number,
                b.started_at.isoformat(" ", "minutes"),
                b.finished_at.isoformat(" ", "minutes"),
                b.malaxing_temp_c,
                b.malaxing_minutes,
                b.oil_litres,
            )
            for b in world.batches
        ],
    )
    _write(
        target / "batch_deliveries.csv",
        ["batch_no", "delivery_no"],
        [(b.number, d.number) for b in world.batches for d in b.deliveries],
    )

    missing = set(rng.choice(len(world.batches), size=17, replace=False).tolist())
    slipped = set(rng.choice(len(world.batches), size=5, replace=False).tolist()) - missing
    problems["lab_results_missing"] = len(missing)
    problems["lab_acidity_decimal_slips"] = len(slipped)
    rows = []
    for i, b in enumerate(world.batches):
        if i in missing:
            continue
        acidity = round(b.acidity_pct * 100) if i in slipped else b.acidity_pct
        tested = b.finished_at.date() + timedelta(days=int(rng.integers(1, 4)))
        rows.append((b.number, tested.isoformat(), acidity, b.peroxide, b.polyphenols))
    _write(
        target / "lab_results.csv",
        ["batch_no", "tested_on", "acidity_pct", "peroxide_meq", "polyphenols_mg_kg"],
        rows,
    )

    _write(
        target / "tank_movements.csv",
        [
            "movement_id",
            "moved_at",
            "tank_code",
            "kind",
            "litres",
            "batch_no",
            "lot_code",
            "other_tank",
        ],
        [
            (
                i,
                m.at.isoformat(" ", "minutes"),
                m.tank,
                m.kind,
                round(m.litres, 2),
                m.batch,
                m.lot,
                m.other_tank,
            )
            for i, m in enumerate(world.cellar.movements, start=1)
        ],
    )
    _write(
        target / "lots.csv",
        ["lot_code", "sku", "tank_code", "bottled_at", "litres", "units"],
        [
            (
                lot.code,
                lot.sku,
                lot.tank,
                lot.bottled_at.isoformat(" ", "minutes"),
                round(lot.litres, 2),
                lot.units,
            )
            for lot in world.cellar.lots.values()
        ],
    )
    # The traceability app knows which batches are in every lot, and exports the blend.
    _write(
        target / "lot_blends.csv",
        ["lot_code", "batch_no", "litres"],
        [
            (lot.code, batch, round(litres, 3))
            for lot in world.cellar.lots.values()
            for batch, litres in lot.blend.items()
            if litres >= 0.0005
        ],
    )
    shipments = []
    for number, order in enumerate(world.orders, start=1):
        for sku, lot, units in order.lots:
            shipments.append(
                (
                    f"S-{number:06d}",
                    order.number,
                    order.customer.code,
                    order.day.isoformat(),
                    sku,
                    lot,
                    units,
                )
            )
    _write(
        target / "shipments.csv",
        ["shipment_no", "invoice_no", "customer_code", "shipped_on", "sku", "lot_code", "units"],
        shipments,
    )
    _write(
        target / "stock_counts.csv",
        ["counted_on", "stock_type", "item", "quantity"],
        [(d.isoformat(), kind, item, value) for d, kind, item, value in world.stock_counts],
    )


# --------------------------------------------------------------------------- reference


def _write_reference(world: World, target: Path) -> None:
    _write(
        target / "customers.csv",
        ["customer_code", "name", "segment", "channel", "country_code", "customer_since"],
        [(c.code, c.name, c.segment, c.channel, c.country, c.first_day.isoformat()) for c in world.customers],
    )
    _write(
        target / "customer_tiers.csv",
        ["customer_code", "valid_from", "tier"],
        [(c.code, d.isoformat(), t) for c in world.customers for d, t in c.tiers],
    )
    _write(
        target / "price_list.csv",
        ["sku", "valid_from", "list_price_eur"],
        [(sku, d.isoformat(), price) for d, prices in PRICE_LIST.items() for sku, price in prices.items()],
    )
    _write(
        target / "oil_costs.csv",
        ["crop_year", "oil_cost_eur_per_litre"],
        OIL_COST_EUR_PER_LITRE.items(),
    )
    _write(
        target / "fx_rates.csv",
        ["month", "currency", "units_per_eur"],
        [(d.isoformat(), c, r) for d, c, r in world.fx],
    )


def _write_freight(world: World, target: Path) -> None:
    by_year: dict[int, list] = defaultdict(list)
    for order in world.orders:
        if order.freight_eur:
            by_year[order.day.year].append((order.number, order.freight_eur))
    for year, rows in by_year.items():
        _write(target / f"freight_{year}.csv", ["invoice_no", "freight_cost_eur"], rows)


# --------------------------------------------------------------------------- sales


def _write_sales(world: World, target: Path, rng, problems) -> None:
    """One file per month. Two of them repeat the last days of the month before."""
    lines = []
    for order in world.orders:
        for line_no, line in enumerate(order.lines, start=1):
            lines.append(
                (
                    order.day,
                    order.number,
                    line_no,
                    order.customer,
                    line.sku,
                    line.ordered,
                    line.units,
                    line.unit_price,
                    line.discount_pct,
                    line.net_amount,
                    order.currency,
                )
            )
    for note in world.credit_notes:
        line = note.order.lines[note.line_no - 1]
        lines.append(
            (
                note.day,
                note.number,
                1,
                note.order.customer,
                line.sku,
                0,
                -note.units,
                line.unit_price,
                line.discount_pct,
                -note.amount,
                note.order.currency,
            )
        )
    lines.sort(key=lambda row: (row[0], row[1], row[2]))

    months: dict[date, list] = defaultdict(list)
    for row in lines:
        months[row[0].replace(day=1)].append(_messy(row, rng, problems))
    for month in (date(2024, 5, 1), date(2025, 2, 1), date(2025, 10, 1)):
        months[month].insert(0, _test_invoice(month))
        problems["test_invoice_lines"] += 1
    for month, days in ((date(2024, 3, 1), 2), (date(2025, 8, 1), 3)):
        previous = (month - timedelta(days=1)).replace(day=1)
        repeated = [r for r in months[previous] if r["day"] >= month - timedelta(days=days)]
        months[month] = repeated + months[month]
        problems["sales_lines_exported_twice"] += len(repeated)

    for month, rows in sorted(months.items()):
        old = month < ACCOUNTING_UPGRADE
        _write(
            target / f"sales_{month:%Y-%m}.csv",
            SALES_HEADER_OLD if old else SALES_HEADER_NEW,
            [_format_row(row, old) for row in rows],
            delimiter=";" if old else ",",
            bom=old,
        )


def _messy(row, rng, problems) -> dict:
    day, number, line_no, customer, sku, ordered, units, price, discount, amount, currency = row
    names = COUNTRY_ALBANIAN if day < ACCOUNTING_UPGRADE else COUNTRY_ENGLISH
    country = names[customer.country]
    if rng.random() < 0.10:
        country = str(rng.choice(COUNTRY_VARIANTS[customer.country]))
        if country not in STANDARD_COUNTRY_NAMES:
            problems["country_spellings_corrected"] += 1
    if rng.random() < 0.005:
        sku = str(rng.choice([sku.lower(), sku.replace("-", " "), f" {sku} "]))
        problems["product_codes_corrected"] += 1
    blank = discount == 0 and rng.random() < 0.3
    return {
        "day": day,
        "number": number,
        "line_no": line_no,
        "customer": customer.code,
        "name": customer.name,
        "country": country,
        "sku": sku,
        "ordered": ordered,
        "units": units,
        "price": price,
        "discount": None if blank else discount,
        "amount": amount,
        "currency": currency,
    }


def _test_invoice(month: date) -> dict:
    return {
        "day": month,
        "number": f"TEST-{month:%y%m}",
        "line_no": 1,
        "customer": "TEST",
        "name": "TEST - mos e perdor",
        "country": "AL",
        "sku": "EV-500",
        "ordered": 1,
        "units": 1,
        "price": 1.0,
        "discount": 0.0,
        "amount": 1.0,
        "currency": "EUR",
    }


def _format_row(row: dict, old: bool) -> list:
    if old:
        day, number = row["day"].strftime("%d.%m.%Y"), _albanian_number
    else:
        day, number = row["day"].isoformat(), _plain_number
    discount = "" if row["discount"] is None else number(row["discount"])
    return [
        row["number"],
        row["line_no"],
        day,
        row["customer"],
        row["name"],
        row["country"],
        row["sku"],
        row["ordered"],
        row["units"],
        number(row["price"]),
        discount,
        number(row["amount"]),
        row["currency"],
    ]


def _albanian_number(value: float) -> str:
    """1234.5 becomes '1.234,50'."""
    return f"{value:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def _plain_number(value: float) -> str:
    return f"{value:.2f}"
