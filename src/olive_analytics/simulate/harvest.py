"""Harvest deliveries and pressing batches, with the lab result of every batch.

Four effects are built in on purpose. `docs/planted_effects.md` lists them with their true
size, so the analysis in this project can be checked against a known answer.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

import numpy as np

from ..config import END, START, crop_year
from .reference import GROVES, SEASON_FACTOR, VARIETIES, Grove

# From this date trucks book a delivery slot, so olives wait less before pressing.
SLOT_BOOKING_START = date(2025, 10, 1)

# The pressing line stood still for four days in the middle of the 2024 harvest.
LINE_STOP = (datetime(2024, 11, 14, 6), datetime(2024, 11, 18, 6))

MILL_KG_PER_HOUR = 2_600
MAX_BATCH_KG = 8_600
OIL_KG_PER_LITRE = 0.916


@dataclass
class Delivery:
    number: str
    grove: Grove
    harvested_at: datetime
    received_at: datetime
    net_kg: int
    press_from: datetime  # earliest moment the mill takes it; not part of the source data


@dataclass
class Batch:
    number: str
    deliveries: list[Delivery]
    started_at: datetime
    finished_at: datetime
    malaxing_temp_c: float
    malaxing_minutes: int
    oil_litres: int
    acidity_pct: float
    peroxide: float
    polyphenols: int
    tank_group: str

    @property
    def olives_kg(self) -> int:
        return sum(d.net_kg for d in self.deliveries)


def grade(acidity_pct: float, peroxide: float) -> str:
    """Grade by the chemical limits of the EU olive oil rules (the taste panel is left out)."""
    if acidity_pct <= 0.8 and peroxide <= 20:
        return "EV"
    if acidity_pct <= 2.0 and peroxide <= 20:
        return "V"
    return "L"


def season_progress(day: date) -> float:
    """0 at the start of the harvest (10 October), 1 at its end (20 January)."""
    first = day.year if day.month >= 9 else day.year - 1
    return float(np.clip((day - date(first, 10, 10)).days / 102, 0, 1))


def build_deliveries(rng: np.random.Generator) -> list[Delivery]:
    deliveries: list[Delivery] = []
    for first_year in range(START.year, END.year + 1):
        season = crop_year(date(first_year, 10, 1))
        for grove in GROVES:
            total_kg = grove.expected_kg * SEASON_FACTOR[season] * rng.lognormal(0, 0.10)
            trucks = max(3, round(total_kg / 3_700))
            weights = rng.dirichlet(np.full(trucks, 14.0)) * total_kg
            start = date(first_year, *grove.harvest_start) + timedelta(days=int(rng.integers(-3, 6)))
            days = _picking_days(start, trucks, rng)
            for day, kg in zip(days, weights, strict=True):
                deliveries.append(_delivery(grove, day, kg, rng))
    deliveries = [d for d in deliveries if START <= d.harvested_at.date() <= END]
    deliveries.sort(key=lambda d: d.received_at)
    counters: dict[str, int] = {}
    for d in deliveries:
        season = crop_year(d.received_at.date())
        counters[season] = counters.get(season, 0) + 1
        d.number = f"D{season[2:4]}-{counters[season]:04d}"
    return deliveries


def _picking_days(start: date, trucks: int, rng: np.random.Generator) -> list[date]:
    """Weather and crews allow two or three picking days a week, and never a Sunday."""
    days, day = [], start
    while len(days) < trucks:
        if day.weekday() != 6 and rng.random() > 0.62:
            days.append(day)
        day += timedelta(days=1)
    return days


def _delivery(grove: Grove, day: date, kg: float, rng: np.random.Generator) -> Delivery:
    harvested_at = datetime(day.year, day.month, day.day, 12) + timedelta(minutes=int(rng.integers(0, 330)))
    travel_hours = 0.7 + grove.distance_km / 42 + rng.exponential(0.4)
    received_at = harvested_at + timedelta(hours=travel_hours)
    slot_kept = day >= SLOT_BOOKING_START and rng.random() > 0.15
    if slot_kept:
        wait = 8.5 * rng.lognormal(0, 0.42)
    else:
        peak = 1.22 if day.month == 11 else 1.0
        wait = 21.5 * peak * rng.lognormal(0, 0.52)
    wait = max(wait + 0.03 * grove.distance_km, travel_hours + 0.5)
    return Delivery(
        number="",
        grove=grove,
        harvested_at=harvested_at.replace(second=0, microsecond=0),
        received_at=received_at.replace(second=0, microsecond=0),
        net_kg=int(round(np.clip(kg, 900, 7_400), -1)),
        press_from=harvested_at + timedelta(hours=min(wait, 110)),
    )


def build_batches(deliveries: list[Delivery], rng: np.random.Generator) -> list[Batch]:
    """Press deliveries in order of arrival. Small loads of one variety share a batch."""
    waiting = sorted(deliveries, key=lambda d: d.press_from)
    batches: list[Batch] = []
    line_free_at = datetime.min
    counters: dict[str, int] = {}
    while waiting:
        first = waiting.pop(0)
        group = [first]
        for other in list(waiting):
            if other.press_from > first.press_from + timedelta(hours=7):
                break
            same_variety = other.grove.variety == first.grove.variety
            fits = sum(d.net_kg for d in group) + other.net_kg <= MAX_BATCH_KG
            if same_variety and fits:
                group.append(other)
                waiting.remove(other)
        started_at = max(line_free_at, max(d.press_from for d in group))
        if LINE_STOP[0] <= started_at < LINE_STOP[1]:
            started_at = LINE_STOP[1]
        season = crop_year(started_at.date())
        counters[season] = counters.get(season, 0) + 1
        batch = _press(f"B{season[2:4]}-{counters[season]:04d}", group, started_at, rng)
        batches.append(batch)
        line_free_at = batch.finished_at + timedelta(minutes=20)
    return [b for b in batches if b.finished_at.date() <= END]


def _press(number: str, group: list[Delivery], started_at: datetime, rng: np.random.Generator) -> Batch:
    olives_kg = sum(d.net_kg for d in group)
    variety = VARIETIES[group[0].grove.variety]
    progress = season_progress(started_at.date())
    season = crop_year(started_at.date())
    waited = sum(d.net_kg * (started_at - d.harvested_at).total_seconds() / 3600 for d in group) / olives_kg

    temp = float(np.clip(rng.normal(27.0, 1.15), 24.0, 31.0))
    minutes = int(np.clip(rng.normal(38, 4), 28, 52))

    # Planted effect 1: every hour between picking and pressing raises the acidity.
    fly_year = 0.05 if season == "2024/25" else 0.0
    acidity = 0.20 + 0.0065 * waited + 0.00013 * waited**2 + 0.10 * progress
    acidity = (acidity + variety.acidity_offset + fly_year) * rng.lognormal(0, 0.15)
    peroxide = 5.2 + 0.055 * waited + 1.8 * progress + rng.normal(0, 1.0)

    # Planted effect 2: a warmer paste gives more oil, but fewer polyphenols.
    light_crop = 0.45 if SEASON_FACTOR[season] < 1 else -0.35
    oil_yield = variety.oil_yield_pct + 3.0 * progress + 0.22 * (temp - 27) + light_crop
    oil_yield += rng.normal(0, 0.5)
    polyphenols = variety.polyphenols * (1.14 - 0.42 * progress) - 14 * (temp - 27)
    polyphenols += -1.1 * waited + rng.normal(0, 24)

    acidity = round(float(acidity), 2)
    peroxide = round(float(np.clip(peroxide, 2.5, 24)), 1)
    polyphenols = int(np.clip(polyphenols, 60, 620))
    tank_group = grade(acidity, peroxide)
    if tank_group == "EV" and progress <= 0.22 and polyphenols >= 415:
        tank_group = "EH"
    return Batch(
        number=number,
        deliveries=group,
        started_at=started_at.replace(second=0, microsecond=0),
        finished_at=(
            started_at + timedelta(minutes=minutes + 35, hours=olives_kg / MILL_KG_PER_HOUR)
        ).replace(second=0, microsecond=0),
        malaxing_temp_c=round(temp, 1),
        malaxing_minutes=minutes,
        oil_litres=round(olives_kg * oil_yield / 100 / OIL_KG_PER_LITRE),
        acidity_pct=acidity,
        peroxide=peroxide,
        polyphenols=polyphenols,
        tank_group=tank_group,
    )
