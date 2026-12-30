"""Run the pipeline: load the source files, build and test the warehouse, forecast, export."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import duckdb

from .config import DBT_DIR, MARTS_DIR, WAREHOUSE
from .forecast import run_forecast
from .load import load_raw


def build() -> None:
    print("1/4  Loading source files")
    WAREHOUSE.unlink(missing_ok=True)
    for table, rows in load_raw().items():
        print(f"     {table:<24}{rows:>8,} rows")

    print("2/4  Building and testing the warehouse with dbt")
    run_dbt("build")

    print("3/4  Forecasting demand")
    with duckdb.connect(str(WAREHOUSE)) as con:
        save_test_results(con)
        run_forecast(con)

    print("4/4  Exporting the marts to data/marts")
    export_marts()
    print("Done. Start the dashboard with: streamlit run dashboard/app.py")


def run_dbt(*args: str, warehouse: Path = WAREHOUSE) -> None:
    """Run dbt inside this process, so it works the same on Windows, macOS and Linux."""
    os.environ["OLIVE_WAREHOUSE"] = str(warehouse)
    os.environ.setdefault("DBT_SEND_ANONYMOUS_USAGE_STATS", "false")
    from dbt.cli.main import dbtRunner

    folder = str(DBT_DIR)
    result = dbtRunner().invoke([*args, "--project-dir", folder, "--profiles-dir", folder, "--quiet"])
    if not result.success:
        raise SystemExit(f"dbt {' '.join(args)} failed: {result.exception or 'see the log above'}")


def save_test_results(con: duckdb.DuckDBPyConnection) -> None:
    """Keep the outcome of every dbt test in plain words, so the dashboard can show it."""
    results = json.loads((DBT_DIR / "target" / "run_results.json").read_text(encoding="utf-8"))
    manifest = json.loads((DBT_DIR / "target" / "manifest.json").read_text(encoding="utf-8"))
    nodes = manifest["nodes"] | manifest.get("unit_tests", {})
    con.execute(
        "create or replace table marts.dq_tests "
        "(description varchar, checked_table varchar, status varchar, failing_rows int)"
    )
    for result in results["results"]:
        node = nodes[result["unique_id"]]
        if node["resource_type"] in ("test", "unit_test"):
            con.execute(
                "insert into marts.dq_tests values (?, ?, ?, ?)",
                [_in_words(node), _checked_table(node), result["status"], result["failures"] or 0],
            )


def _checked_table(node: dict) -> str:
    if attached := node.get("attached_node"):
        return attached.split(".")[-1]
    if node["resource_type"] == "unit_test":
        return node["model"]
    parents = [p.split(".")[-1] for p in node["depends_on"]["nodes"]]
    return next((p for p in parents if p.startswith(("fct_", "dim_"))), parents[0])


def _in_words(node: dict) -> str:
    """'unique' on column sku becomes 'sku is unique'."""
    generic = node.get("test_metadata")
    if not generic:
        return node["name"].removeprefix("assert_").replace("_", " ").capitalize()
    arguments, column = generic["kwargs"], node.get("column_name")
    match generic["name"]:
        case "unique":
            return f"{column} is unique"
        case "not_null":
            return f"{column} is never empty"
        case "accepted_values":
            return f"{column} has only known values"
        case "in_range":
            return f"{column} is between {arguments['minimum']} and {arguments['maximum']}"
        case "relationships":
            return f"{column} exists in {arguments['to'].split(chr(39))[1]}"
        case "unique_combination":
            return f"One row per {', '.join(arguments['columns'])}"
        case other:
            return f"{other} on {column}"


def export_marts() -> None:
    """Write every mart as Parquet. The dashboard and Power BI read these files."""
    shutil.rmtree(MARTS_DIR, ignore_errors=True)
    MARTS_DIR.mkdir(parents=True)
    with duckdb.connect(str(WAREHOUSE)) as con:
        tables = con.execute(
            "select table_name from information_schema.tables where table_schema = 'marts'"
        ).fetchall()
        for (table,) in sorted(tables):
            target = MARTS_DIR / f"{table}.parquet"
            con.execute(
                f"copy (select * from marts.{table} order by all) to '{target.as_posix()}' "
                "(format parquet, compression zstd)"
            )
