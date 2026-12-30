"""Load the source files into the `raw` schema of the warehouse, unchanged and as text.

Nothing is cleaned here. Keeping the raw text means every correction is made in SQL, where it
can be read, tested and explained.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

from .config import RAW_DIR, WAREHOUSE


def load_raw(raw_dir: Path = RAW_DIR, warehouse: Path = WAREHOUSE) -> dict[str, int]:
    """Create one raw table per source and return the number of rows in each."""
    warehouse.parent.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    with duckdb.connect(str(warehouse)) as con:
        con.execute("create schema if not exists raw")
        for folder in ("production", "reference"):
            for file in sorted((raw_dir / folder).glob("*.csv")):
                counts[file.stem] = _load(con, file.stem, [file], delimiter=",")
        counts["freight"] = _load(con, "freight", sorted((raw_dir / "freight").glob("*.csv")), ",")

        old, new = _split_sales_files(sorted((raw_dir / "sales").glob("*.csv")))
        counts["sales_until_june_2025"] = _load(con, "sales_until_june_2025", old, ";")
        counts["sales_from_july_2025"] = _load(con, "sales_from_july_2025", new, ",")
    return counts


def _split_sales_files(files: list[Path]) -> tuple[list[Path], list[Path]]:
    """The accounting upgrade changed the layout, so look at each header, not at the date."""
    old, new = [], []
    for file in files:
        with file.open(encoding="utf-8-sig") as lines:
            header = lines.readline()
        (old if header.startswith("Nr. fature;") else new).append(file)
    return old, new


def _load(con: duckdb.DuckDBPyConnection, table: str, files: list[Path], delimiter: str) -> int:
    if not files:
        raise FileNotFoundError(f"no source files for raw.{table}")
    con.execute(
        f"""
        create or replace table raw."{table}" as
        select * exclude (filename), parse_filename(filename) as _source_file
        from read_csv(?, delim = ?, header = true, all_varchar = true, filename = true)
        """,
        [[str(f) for f in files], delimiter],
    )
    return con.execute(f'select count(*) from raw."{table}"').fetchone()[0]
