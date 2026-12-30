"""The dashboard reads the files in data/marts. They must belong to the current code and data."""

from __future__ import annotations

import pytest

from olive_analytics.config import MARTS_DIR
from olive_analytics.forecast import run_forecast


@pytest.fixture(scope="module")
def current(warehouse):
    run_forecast(warehouse)
    return warehouse


# The forecast comes from a numerical search, which stops at slightly different points on different
# computers. The backtest repeats that search many times, so it differs most.
FORECAST_TOLERANCE = {  # relative, absolute
    "forecast_backtest": (0.05, 1),
    "forecast_accuracy": (0, 0.5),  # percentage points
    "forecast_demand": (0.005, 1),
    "stock_outlook": (0.005, 100),  # the misses of ten months add up
}

# dq_tests holds the outcome of the last run, not data.
FILES = [f for f in sorted(MARTS_DIR.glob("*.parquet")) if f.stem != "dq_tests"]


@pytest.mark.parametrize("file", FILES, ids=lambda f: f.stem)
def test_committed_mart_equals_a_fresh_build(current, file):
    fresh = current.execute(f"select * from marts.{file.stem} order by all").df()
    committed = current.execute(f"select * from read_parquet('{file.as_posix()}') order by all").df()
    assert list(fresh.columns) == list(committed.columns)
    assert len(fresh) == len(committed)
    # Sums over many rows can differ in the last digit from one run to the next.
    relative, absolute = FORECAST_TOLERANCE.get(file.stem, (1e-6, 1e-6))
    for column in fresh.columns:
        if fresh[column].dtype.kind == "f":
            assert fresh[column].to_numpy() == pytest.approx(
                committed[column].to_numpy(), rel=relative, abs=absolute, nan_ok=True
            ), column
        else:
            assert fresh[column].equals(committed[column]), column
