"""Power BI cannot run in CI, so check what can break without anyone noticing.

If a mart loses a column, or a measure refers to something that does not exist, these tests
fail before a report user sees an error.
"""

from __future__ import annotations

import re
from pathlib import Path

import duckdb
import metrics
import pytest

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "powerbi" / "Kodra Estate.SemanticModel" / "definition"
TABLE_FILES = sorted((MODEL / "tables").glob("*.tmdl"))


def names(pattern: str, text: str) -> list[str]:
    return [quoted or plain for quoted, plain in re.findall(pattern, text, flags=re.M)]


@pytest.fixture(scope="module")
def model() -> dict[str, set[str]]:
    """Table name -> column names."""
    return {
        f.stem: set(names(r"^\tcolumn (?:'([^']+)'|(\S+))", f.read_text(encoding="utf-8")))
        for f in TABLE_FILES
    }


@pytest.fixture(scope="module")
def measures() -> dict[str, str]:
    """Measure name -> DAX."""
    text = (MODEL / "tables" / "Measures.tmdl").read_text(encoding="utf-8")
    result = {}
    for block in re.split(r"^\tmeasure ", text, flags=re.M)[1:]:
        name, body = block.split("=", 1)
        dax = re.split(r"^\t\t(?:formatString|displayFolder):", body, flags=re.M)[0]
        result[name.strip().strip("'")] = dax
    return result


@pytest.mark.parametrize("file", [f for f in TABLE_FILES if f.stem != "Measures"], ids=lambda f: f.stem)
def test_every_source_column_exists_in_the_mart(file):
    text = file.read_text(encoding="utf-8")
    mart = re.search(r'LoadMart\("(\w+)"\)', text).group(1)
    path = (metrics.MARTS_DIR / f"{mart}.parquet").as_posix()
    available = {row[0] for row in duckdb.execute(f"describe select * from '{path}'").fetchall()}
    wanted = set(re.findall(r"sourceColumn: (\w+)", text))
    assert wanted and wanted <= available


def test_every_relationship_uses_existing_columns(model):
    text = (MODEL / "relationships.tmdl").read_text(encoding="utf-8")
    ends = re.findall(r"(?:from|to)Column: (?:'([^']+)'|(\w+))\.(?:'([^']+)'|(\w+))", text)
    assert len(ends) >= 20
    for quoted_table, table, quoted_column, column in ends:
        assert (quoted_column or column) in model[quoted_table or table]


def test_every_measure_refers_to_existing_columns_and_measures(model, measures):
    assert len(measures) > 25
    for name, dax in measures.items():
        code = re.sub(r'"[^"]*"', '""', dax)
        qualified = r"(?:'([^']+)'|\b([A-Za-z]\w*))\[([^\]]+)\]"
        for quoted, plain, column in re.findall(qualified, code):
            assert column in model[quoted or plain], f"{name}: {quoted or plain}[{column}]"
        for reference in re.findall(r"(?<![\w'])\[([^\]]+)\]", code):
            assert reference in measures, f"{name}: [{reference}]"


def test_the_control_values_in_the_guide_are_up_to_date():
    """The guide lists values to compare after the first refresh, so they must be right."""
    guide = (ROOT / "powerbi" / "README.md").read_text(encoding="utf-8")
    p = metrics.period(2026)
    kpis, before = metrics.kpis(p), metrics.kpis(p.previous)
    bridge = metrics.price_volume_mix(p)
    for value in (
        f"€{kpis.net_sales:,.0f}",
        f"{kpis.margin_pct:.1f}%",
        f"{kpis.litres:,.0f}",
        f"{100 * (kpis.net_sales / before.net_sales - 1):.1f}%",
        f"€{bridge['volume']:,.0f}",
        f"€{bridge['mix']:,.0f}",
        f"€{bridge['price']:,.0f}",
    ):
        assert f"| {value} |" in guide, value
