"""Paths and dates used by every step of the pipeline."""

from __future__ import annotations

from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

RAW_DIR = ROOT / "data" / "raw"
MARTS_DIR = ROOT / "data" / "marts"
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
DBT_DIR = ROOT / "dbt"

# The simulated company starts using its production system on START.
# END is the "today" of the dataset: every dashboard figure is as of this date.
START = date(2023, 10, 1)
END = date(2026, 11, 30)

SEED = 20261130


def crop_year(day: date) -> str:
    """Return the olive crop year of a date, for example '2025/26'.

    The crop year runs from October to September, so one harvest is never split
    over two years.
    """
    first = day.year if day.month >= 10 else day.year - 1
    return f"{first}/{(first + 1) % 100:02d}"
