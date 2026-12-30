"""Demand forecast for bottled oil, and whether the stock lasts until the next harvest.

Two choices matter more than the model:

* Demand is what customers ordered, not what was shipped. In autumn 2025 the cellar ran low,
  and learning from shipments would teach the model that customers wanted less.
* The 5 l tin of virgin oil was discontinued in March 2026 and its buyers moved to extra
  virgin. Demand therefore covers all bottled oil. Looking at extra virgin alone would take
  this one-time move for growth.

Three simple models compete in a rolling backtest. Random misses cancel out over the months,
but a forecast that is always too low empties the cellar. The score therefore adds the bias to
the error, and the model with the lowest score is used.
"""

from __future__ import annotations

import warnings

import duckdb
import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

HORIZON = 10  # December 2026 to September 2027, the last month before the next harvest
BACKTEST_ORIGINS = 9
MAX_BACKTEST_HORIZON = 6

# --------------------------------------------------------------------------- models


def last_year(history: pd.Series, horizon: int) -> np.ndarray:
    """The same month one year earlier."""
    return np.array([history.iloc[-12 + h % 12] for h in range(horizon)])


def last_year_with_growth(history: pd.Series, horizon: int) -> np.ndarray:
    """The same month one year earlier, times the growth of the last twelve months."""
    growth = 1.0
    if len(history) >= 24:
        growth = history.iloc[-12:].sum() / history.iloc[-24:-12].sum()
    return last_year(history, horizon) * growth


def exponential_smoothing(history: pd.Series, horizon: int) -> np.ndarray:
    """Holt-Winters with a damped trend and multiplicative seasons."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fitted = ExponentialSmoothing(
            history.to_numpy(dtype=float),
            trend="add",
            damped_trend=True,
            seasonal="mul",
            seasonal_periods=12,
            initialization_method="estimated",
        ).fit()
        return np.asarray(fitted.forecast(horizon))


MODELS = {
    "Same month last year": last_year,
    "Last year plus growth": last_year_with_growth,
    "Exponential smoothing": exponential_smoothing,
}

# --------------------------------------------------------------------------- data


def monthly_demand(con: duckdb.DuckDBPyConnection) -> pd.Series:
    """Litres of bottled oil that customers ordered per month."""
    frame = con.execute(
        """
        select date_trunc('month', sales.invoice_date)::date as month_start,
               sum(sales.units_ordered * products.litres_per_unit)::double as litres
        from marts.fct_sales as sales
        inner join marts.dim_product as products using (sku)
        where products.pack != 'Bulk'
        group by 1
        order by 1
        """
    ).df()
    index = pd.DatetimeIndex(frame["month_start"], freq="MS")
    return pd.Series(frame["litres"].to_numpy(), index=index, name="litres")


# --------------------------------------------------------------------------- backtest


def backtest(demand: pd.Series) -> pd.DataFrame:
    """Forecast from nine points in the past and compare with what really happened."""
    rows = []
    for back in range(BACKTEST_ORIGINS, 0, -1):
        history, future = demand.iloc[:-back], demand.iloc[-back:]
        horizon = min(back, MAX_BACKTEST_HORIZON)
        for name, model in MODELS.items():
            for h, forecast in enumerate(model(history, horizon), start=1):
                rows.append(
                    {
                        "model": name,
                        "made_after": history.index[-1].date(),
                        "month_start": future.index[h - 1].date(),
                        "months_ahead": h,
                        "forecast_litres": float(forecast),
                        "actual_litres": float(future.iloc[h - 1]),
                    }
                )
    return pd.DataFrame(rows)


def accuracy(results: pd.DataFrame) -> pd.DataFrame:
    """Error (WAPE), bias and score of every model, best model first.

    WAPE is the sum of all misses divided by the sum of the real demand.
    """
    results = results.assign(miss=(results.forecast_litres - results.actual_litres).abs())
    results["error"] = results.forecast_litres - results.actual_litres
    grouped = results.groupby("model")[["miss", "error", "actual_litres"]].sum()
    table = pd.DataFrame(
        {
            "wape_pct": 100 * grouped.miss / grouped.actual_litres,
            "bias_pct": 100 * grouped.error / grouped.actual_litres,
        }
    )
    table["score"] = table.wape_pct + table.bias_pct.abs()
    return table.sort_values("score").round(1).reset_index()


# --------------------------------------------------------------------------- forecast


def forecast_demand(demand: pd.Series, results: pd.DataFrame) -> pd.DataFrame:
    """Forecast with the best model. The band covers 80% of the misses in the backtest."""
    best = accuracy(results).iloc[0]["model"]
    ratio = results[results.model == best].eval("actual_litres / forecast_litres")
    low, high = ratio.quantile([0.10, 0.90])
    months = pd.date_range(demand.index[-1] + pd.offsets.MonthBegin(), periods=HORIZON, freq="MS")
    litres = MODELS[best](demand, HORIZON)
    return pd.DataFrame(
        {
            "month_start": months.date,
            "model": best,
            "litres": litres.round(0),
            "low_litres": (litres * min(low, 1.0)).round(0),
            "high_litres": (litres * max(high, 1.0)).round(0),
        }
    )


def stock_outlook(con: duckdb.DuckDBPyConnection, forecast: pd.DataFrame) -> pd.DataFrame:
    """Project the extra virgin stock: today's stock, plus the rest of the harvest, minus demand.

    The rest of the harvest is estimated from earlier years: by the end of November, a known
    share of the season's extra virgin oil was already in the tanks. A value below zero is
    the shortage that would build up if nothing changes.
    """
    start = con.execute(
        """
        select sum(counted_litres) from marts.fct_stock_month_end
        where oil_type like 'Extra virgin%'
          and counted_on = (select max(counted_on) from marts.fct_stock_month_end)
        """
    ).fetchone()[0]
    still_to_come = _rest_of_harvest(con)
    rows = []
    expected = low = high = start
    for row in forecast.itertuples():
        arrival = still_to_come.get(row.month_start.month, 0.0)
        expected += arrival - row.litres
        low += arrival - row.high_litres
        high += arrival - row.low_litres
        rows.append((row.month_start, arrival, expected, low, high))
    frame = pd.DataFrame(
        rows,
        columns=["month_start", "harvest_litres", "stock_litres", "low_litres", "high_litres"],
    )
    return frame.round(0)


def _rest_of_harvest(con: duckdb.DuckDBPyConnection) -> dict[int, float]:
    """Extra virgin litres still expected in December and January of the current crop year."""
    frame = con.execute(
        """
        select crop_year, month(pressed_date) as month, sum(oil_litres)::double as litres
        from marts.fct_batches
        where oil_grade = 'Extra virgin'
        group by all
        """
    ).df()
    table = frame.pivot(index="crop_year", columns="month", values="litres").fillna(0.0)
    current = table.index.max()
    by_november = table[[10, 11]].sum(axis=1)
    past = table.drop(index=current)
    so_far = by_november[current]
    return {
        month: float(so_far * (past[month].sum() / by_november[past.index].sum()))
        for month in (12, 1)
        if month in table
    }


def run_forecast(con: duckdb.DuckDBPyConnection) -> None:
    """Create the forecast tables next to the other marts."""
    demand = monthly_demand(con)
    results = backtest(demand)
    forecast = forecast_demand(demand, results)
    tables = {
        "forecast_demand": forecast,
        "forecast_accuracy": accuracy(results),
        "forecast_backtest": results,
        "stock_outlook": stock_outlook(con, forecast),
    }
    for name, frame in tables.items():
        con.register("frame", frame)
        con.execute(f"create or replace table marts.{name} as select * from frame")
        con.unregister("frame")
