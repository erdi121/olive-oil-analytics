"""The simulated company must be believable: no oil appears, disappears or changes its origin."""

from __future__ import annotations

import filecmp

import pytest

from olive_analytics.config import RAW_DIR, crop_year
from olive_analytics.simulate.raw_files import _albanian_number
from olive_analytics.simulate.reference import PRODUCTS


def test_the_committed_source_files_can_be_reproduced(raw_files):
    folder, _ = raw_files
    names = sorted(p.relative_to(folder) for p in folder.rglob("*.csv"))
    assert names == sorted(p.relative_to(RAW_DIR) for p in RAW_DIR.rglob("*.csv"))
    different = [n for n in names if not filecmp.cmp(folder / n, RAW_DIR / n, shallow=False)]
    assert different == []


def test_no_oil_is_created_or_lost(world):
    pressed = sum(b.oil_litres for b in world.batches)
    in_tanks = sum(t.volume for t in world.cellar.tanks.values())
    bottled = sum(lot.litres for lot in world.cellar.lots.values())
    lost = -sum(m.litres for m in world.cellar.movements if m.kind == "Loss")
    assert pressed == pytest.approx(in_tanks + bottled + lost, abs=0.01)


def test_every_lot_knows_the_origin_of_all_its_oil(world):
    for lot in world.cellar.lots.values():
        assert sum(lot.blend.values()) == pytest.approx(lot.litres, abs=0.001), lot.code


def test_nothing_is_sold_twice(world):
    shipped: dict[str, int] = {}
    for order in world.orders:
        for _, lot, units in order.lots:
            shipped[lot] = shipped.get(lot, 0) + units
    for code, units in shipped.items():
        assert units <= world.cellar.lots[code].units, code


def test_bottles_are_shipped_after_they_are_filled(world):
    for order in world.orders:
        for _, lot, _ in order.lots:
            assert world.cellar.lots[lot].bottled_at.date() <= order.day


def test_oil_grades_are_never_mixed(world):
    group_of = {b.number: b.tank_group for b in world.batches}
    for lot in world.cellar.lots.values():
        allowed = {"EV", "EH"} if PRODUCTS[lot.sku].grade == "EV" else {PRODUCTS[lot.sku].grade}
        assert {group_of[batch] for batch in lot.blend} <= allowed, lot.code


def test_crop_year_changes_in_october():
    from datetime import date

    assert crop_year(date(2025, 9, 30)) == "2024/25"
    assert crop_year(date(2025, 10, 1)) == "2025/26"
    assert crop_year(date(2099, 12, 31)) == "2099/00"


def test_albanian_number_format():
    assert _albanian_number(1234.5) == "1.234,50"
    assert _albanian_number(-1234567.891) == "-1.234.567,89"
