"""Tanks, bottling lots and bottled stock.

Every litre keeps its origin: a tank knows which batches it holds, so every bottling lot can
be traced back to the groves. The recorded blend of each lot is also the answer key for the
traceability app that belongs to this project.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime

from .reference import PRODUCTS, TANKS

EPSILON = 1e-6


@dataclass
class Tank:
    code: str
    capacity: int
    group: str
    volume: float = 0.0
    blend: dict[str, float] = field(default_factory=dict)  # batch number -> litres
    season: str = ""
    filled_since: datetime | None = None

    @property
    def room(self) -> float:
        return self.capacity - self.volume


@dataclass
class Lot:
    code: str
    sku: str
    tank: str
    bottled_at: datetime
    litres: float
    units: int
    blend: dict[str, float]


@dataclass
class Movement:
    at: datetime
    tank: str
    kind: str  # Fill, TransferOut, TransferIn, Bottling, Loss
    litres: float  # positive into the tank, negative out of it
    batch: str = ""
    lot: str = ""
    other_tank: str = ""


class Cellar:
    def __init__(self) -> None:
        self.tanks = {code: Tank(code, capacity, group) for code, capacity, group in TANKS}
        self.movements: list[Movement] = []
        self.lots: dict[str, Lot] = {}
        self.stock: dict[str, deque[list]] = {sku: deque() for sku in PRODUCTS}
        self._lot_counter: dict[int, int] = {}

    # ---------------------------------------------------------------- tanks

    def group_volume(self, group: str) -> float:
        return sum(t.volume for t in self.tanks.values() if t.group == group)

    def fill(self, batch: str, litres: float, group: str, season: str, at: datetime) -> None:
        """Pump a batch into the tank that is being filled, and into the next one if needed."""
        left = litres
        while left > EPSILON:
            tank = self._tank_to_fill(group, season)
            if tank is None and group == "EH":
                group = "EV"
                continue
            if tank is None:
                raise RuntimeError(f"no room for {left:.0f} l of {group} oil on {at:%Y-%m-%d}")
            part = min(left, tank.room)
            if tank.volume <= EPSILON:
                tank.blend, tank.volume, tank.filled_since = {}, 0.0, at
            tank.season = season
            tank.blend[batch] = tank.blend.get(batch, 0.0) + part
            tank.volume += part
            self.movements.append(Movement(at, tank.code, "Fill", part, batch=batch))
            left -= part

    def _tank_to_fill(self, group: str, season: str) -> Tank | None:
        candidates = [t for t in self.tanks.values() if t.group == group and t.room >= 1]
        filling = [t for t in candidates if t.season == season and t.volume > EPSILON]
        empty = [t for t in candidates if t.volume <= EPSILON]
        for choice in (filling, empty, candidates):
            if choice:
                return min(choice, key=lambda t: (t.room, t.code))
        return None

    def _take(self, tank: Tank, litres: float) -> dict[str, float]:
        """Remove oil. A tank is well mixed, so every batch in it shrinks by the same share."""
        litres = min(litres, tank.volume)
        share = litres / tank.volume
        taken = {batch: amount * share for batch, amount in tank.blend.items()}
        if tank.volume - litres <= EPSILON:
            tank.blend, tank.volume, tank.season, tank.filled_since = {}, 0.0, "", None
        else:
            tank.blend = {batch: amount * (1 - share) for batch, amount in tank.blend.items()}
            tank.volume -= litres
        return taken

    def transfer(self, source: str, target: str, litres: float, at: datetime) -> None:
        a, b = self.tanks[source], self.tanks[target]
        season, since = a.season, a.filled_since
        for batch, amount in self._take(a, litres).items():
            b.blend[batch] = b.blend.get(batch, 0.0) + amount
        b.volume += litres
        b.season = b.season or season
        b.filled_since = min(filter(None, (b.filled_since, since)), default=since)
        self.movements.append(Movement(at, source, "TransferOut", -litres, other_tank=target))
        self.movements.append(Movement(at, target, "TransferIn", litres, other_tank=source))

    def lose(self, tank: Tank, litres: float, at: datetime) -> None:
        self._take(tank, litres)
        self.movements.append(Movement(at, tank.code, "Loss", -litres))

    # ---------------------------------------------------------------- lots

    def bottle(self, sku: str, units: int, tank: Tank, at: datetime) -> Lot:
        """Fill one lot from exactly one tank."""
        litres = units * PRODUCTS[sku].litres
        blend = self._take(tank, litres)
        year = at.year
        self._lot_counter[year] = self._lot_counter.get(year, 0) + 1
        code = f"L{year % 100:02d}-{self._lot_counter[year]:04d}"
        lot = Lot(code, sku, tank.code, at, litres, units, blend)
        self.lots[code] = lot
        self.stock[sku].append([code, units])
        self.movements.append(Movement(at, tank.code, "Bottling", -litres, lot=code))
        return lot

    def tank_to_bottle(self, group: str) -> Tank | None:
        """Oldest oil first."""
        filled = [t for t in self.tanks.values() if t.group == group and t.volume >= 60]
        return min(filled, key=lambda t: (t.filled_since, t.volume), default=None)

    def units_in_stock(self, sku: str) -> int:
        return sum(units for _, units in self.stock[sku])

    def ship(self, sku: str, units: int) -> list[tuple[str, int]]:
        """Take bottles from the oldest lots first. Returns less if the stock runs out."""
        shipped = []
        queue = self.stock[sku]
        while units > 0 and queue:
            lot, available = queue[0]
            part = min(units, available)
            shipped.append((lot, part))
            units -= part
            if part == available:
                queue.popleft()
            else:
                queue[0][1] = available - part
        return shipped
