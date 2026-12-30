"""Every number on the dashboard is calculated here, in SQL over the exported marts.

The pages only draw. That keeps the definitions in one place and makes them testable without
starting Streamlit. `docs/metrics.md` explains each definition in words.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

MARTS_DIR = Path(__file__).resolve().parents[1] / "data" / "marts"


@cache
def _connection() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    files = sorted(MARTS_DIR.glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"No data in {MARTS_DIR}. Run `python -m olive_analytics build` first.")
    for file in files:
        con.execute(f"create table {file.stem} as select * from read_parquet('{file.as_posix()}')")
    return con


def query(sql: str, *parameters: object) -> pd.DataFrame:
    return _connection().cursor().execute(sql, list(parameters)).df()


def scalar(sql: str, *parameters: object):
    return _connection().cursor().execute(sql, list(parameters)).fetchone()[0]


# --------------------------------------------------------------------------- periods


@dataclass(frozen=True)
class Period:
    """A year, or the part of it that has data, and the same months one year earlier."""

    year: int
    start: date
    end: date

    @property
    def is_complete(self) -> bool:
        return self.end == date(self.year, 12, 31)

    @property
    def previous(self) -> Period:
        end = date(self.year - 1, self.end.month, self.end.day)
        return Period(self.year - 1, date(self.year - 1, 1, 1), end)

    @property
    def label(self) -> str:
        return str(self.year) if self.is_complete else f"January to {self.end:%B %Y}"


@cache
def as_of() -> date:
    """The last day with data: every figure is as of this date."""
    return scalar("select max(counted_on) from fct_stock_month_end")


def full_years() -> list[int]:
    """Years that can be compared with the year before. Sales start in November 2023."""
    return list(range(2024, as_of().year + 1))


def period(year: int) -> Period:
    return Period(year, date(year, 1, 1), min(date(year, 12, 31), as_of()))


# --------------------------------------------------------------------------- overview


def kpis(p: Period, channel: str | None = None) -> pd.Series:
    return query(
        """
        select
            sum(net_sales_eur) as net_sales,
            sum(margin_eur) as margin,
            100 * sum(margin_eur) / sum(net_sales_eur) as margin_pct,
            sum(litres) as litres,
            100.0 * sum(greatest(units, 0)) filter (where document_type = 'Invoice')
                / sum(units_ordered) as fill_rate_pct,
            count(distinct invoice_no) filter (where document_type = 'Invoice') as invoices,
            count(distinct customer_code) as customers
        from fct_sales
        inner join dim_customer using (customer_key)
        where invoice_date between $1 and $2 and ($3 is null or channel = $3)
        """,
        p.start,
        p.end,
        channel,
    ).iloc[0]


def monthly_sales(year: int) -> pd.DataFrame:
    """Net sales per month, next to the year before. Months without data stay empty."""
    return query(
        """
        with months as (select unnest(range(1, 13)) as month_number),
        sales as (
            select year(invoice_date) as year, month(invoice_date) as month_number,
                   sum(net_sales_eur) as net_sales
            from fct_sales group by all
        )
        select months.month_number, strftime(make_date(2024, months.month_number::int, 1), '%b') as month,
               this_year.net_sales as this_year, last_year.net_sales as last_year
        from months
        left join sales as this_year
            on this_year.month_number = months.month_number and this_year.year = $1
        left join sales as last_year
            on last_year.month_number = months.month_number and last_year.year = $1 - 1
        order by months.month_number
        """,
        year,
    )


def price_volume_mix(p: Period) -> dict[str, float]:
    """Explain the change in net sales against the same months of last year.

    volume  more or fewer litres, at last year's average price per litre
    mix     a shift towards dearer or cheaper products and channels, at last year's prices
    price   the same product in the same channel sold for more or less per litre
    """
    items = query(
        """
        select sku, channel,
            sum(litres) filter (where invoice_date between $1 and $2)::double as q1,
            sum(net_sales_eur) filter (where invoice_date between $1 and $2)::double as v1,
            sum(litres) filter (where invoice_date between $3 and $4)::double as q0,
            sum(net_sales_eur) filter (where invoice_date between $3 and $4)::double as v0
        from fct_sales
        inner join dim_customer using (customer_key)
        group by all
        """,
        p.start,
        p.end,
        p.previous.start,
        p.previous.end,
    ).fillna(0.0)
    p1 = (items.v1 / items.q1).where(items.q1 > 0)
    p0 = (items.v0 / items.q0).where(items.q0 > 0).fillna(p1)  # new items have no old price
    before, after = items.v0.sum(), items.v1.sum()
    average = before / items.q0.sum()
    at_old_prices = (items.q1 * p0.fillna(0.0)).sum()
    return {
        "before": before,
        "volume": (items.q1.sum() - items.q0.sum()) * average,
        "mix": at_old_prices - items.q1.sum() * average,
        "price": after - at_old_prices,
        "after": after,
    }


def sales_by_channel(p: Period) -> pd.DataFrame:
    return query(
        """
        select channel,
            coalesce(sum(net_sales_eur) filter (where invoice_date between $1 and $2), 0) as this_year,
            coalesce(sum(net_sales_eur) filter (where invoice_date between $3 and $4), 0) as last_year
        from fct_sales
        inner join dim_customer using (customer_key)
        group by channel
        order by this_year desc
        """,
        p.start,
        p.end,
        p.previous.start,
        p.previous.end,
    )


# --------------------------------------------------------------------------- harvest and quality


def quality_by_waiting_time() -> pd.DataFrame:
    return query(
        """
        select waiting_time, count(*) as batches,
               100.0 * count(*) filter (where oil_grade = 'Extra virgin') / count(*) as extra_virgin_pct
        from fct_batches
        where oil_grade != 'Not tested' and hours_to_press is not null
        group by waiting_time, waiting_time_order
        order by waiting_time_order
        """
    )


def crop_years() -> pd.DataFrame:
    return query(
        """
        select crop_year,
            sum(olives_kg) / 1000.0 as olives_t,
            sum(oil_litres) as oil_litres,
            100 * sum(oil_kg) / sum(olives_kg) as oil_yield_pct,
            median(hours_to_press) as median_hours,
            100.0 * sum(oil_litres) filter (where oil_grade = 'Extra virgin')
                / sum(oil_litres) filter (where oil_grade != 'Not tested') as extra_virgin_pct,
            avg(acidity_pct) as acidity_pct
        from fct_batches
        group by crop_year
        order by crop_year
        """
    )


def batches() -> pd.DataFrame:
    return query(
        """
        select batch_no, pressed_date, crop_year, variety, olives_kg, hours_to_press, acidity_pct,
               polyphenols_mg_kg, oil_grade
        from fct_batches
        where acidity_pct is not null and hours_to_press is not null
        order by batch_no
        """
    )


def paste_temperature() -> pd.DataFrame:
    """Yield and polyphenols per temperature step, compared with similar batches.

    Similar means the same variety, crop year and month. Without that comparison the late,
    oil-rich olives of December would hide the effect of the temperature.
    """
    return query(
        """
        with compared as (
            select malaxing_temp_c,
                oil_yield_pct - avg(oil_yield_pct) over peers as yield_difference,
                polyphenols_mg_kg - avg(polyphenols_mg_kg) over peers as polyphenol_difference
            from fct_batches
            where polyphenols_mg_kg is not null
            window peers as (partition by variety, crop_year, month(pressed_date))
        )
        select least(greatest(floor(malaxing_temp_c), 25), 28)::int as degrees,
            count(*) as batches,
            avg(yield_difference) as yield_difference,
            avg(polyphenol_difference) as polyphenol_difference
        from compared
        group by 1
        order by 1
        """
    )


def temperature_effect() -> dict[str, float]:
    """Change per extra degree, from a straight line through the differences above."""
    frame = query(
        """
        select malaxing_temp_c - avg(malaxing_temp_c) over peers as x,
            oil_yield_pct - avg(oil_yield_pct) over peers as oil,
            polyphenols_mg_kg - avg(polyphenols_mg_kg) over peers as polyphenols
        from fct_batches
        where polyphenols_mg_kg is not null
        window peers as (partition by variety, crop_year, month(pressed_date))
        """
    ).astype(float)
    return {
        "yield_points": float(np.polyfit(frame.x, frame.oil, 1)[0]),
        "polyphenols": float(np.polyfit(frame.x, frame.polyphenols, 1)[0]),
    }


def slot_booking_value() -> dict[str, float]:
    """What the shorter wait was worth in the 2025/26 crop, against the 2023/24 crop.

    2024/25 is left out because a four-day stop of the pressing line made it look worse. The
    gain is priced at the difference between the 5 l tins of extra virgin and virgin oil.
    """
    years = crop_years().set_index("crop_year")
    before, after = years.loc["2023/24"], years.loc["2025/26"]
    litres = after.oil_litres * (after.extra_virgin_pct - before.extra_virgin_pct) / 100
    price = query(
        """
        select sku, sum(net_sales_eur) / sum(litres) as price
        from fct_sales
        where sku in ('EV-5000', 'V-5000') and year(invoice_date) = 2025
        group by sku
        """
    ).set_index("sku")["price"]
    gap = float(price["EV-5000"] - price["V-5000"])
    return {
        "hours_before": float(before.median_hours),
        "hours_after": float(after.median_hours),
        "share_before": float(before.extra_virgin_pct),
        "share_after": float(after.extra_virgin_pct),
        "litres": float(litres),
        "price_gap": gap,
        "value": float(litres * gap),
    }


# --------------------------------------------------------------------------- sales and margin


def cost_split(p: Period) -> pd.DataFrame:
    """What happens to 100 euro of net sales in every channel."""
    return query(
        """
        select channel,
            sum(net_sales_eur) as net_sales,
            100 * sum(oil_cost_eur) / sum(net_sales_eur) as oil,
            100 * sum(packaging_cost_eur) / sum(net_sales_eur) as packaging,
            100 * sum(freight_cost_eur) / sum(net_sales_eur) as freight,
            100 * sum(margin_eur) / sum(net_sales_eur) as margin
        from fct_sales
        inner join dim_customer using (customer_key)
        where invoice_date between $1 and $2 and channel != 'Bulk'
        group by channel
        order by margin desc
        """,
        p.start,
        p.end,
    )


def far_orders() -> pd.DataFrame:
    """Orders from the markets where freight has a high minimum charge."""
    return query(
        """
        select orders.*, country_name
        from fct_orders as orders
        inner join dim_customer using (customer_key)
        where channel = 'Export' and is_far_market
        order by invoice_no
        """
    )


def margin_by_order_size() -> pd.DataFrame:
    return query(
        """
        select order_size, count(*) as orders,
            count(*) filter (where loses_money) as losing_money,
            sum(net_sales_eur) as net_sales, sum(margin_eur) as margin,
            100 * sum(margin_eur) / sum(net_sales_eur) as margin_pct
        from fct_orders
        inner join dim_customer using (customer_key)
        where channel = 'Export' and is_far_market
        group by order_size, order_size_order
        order by order_size_order
        """
    )


def top_customers(p: Period, channel: str | None = None, limit: int = 12) -> pd.DataFrame:
    return query(
        """
        with monthly as (
            select customer_code, any_value(customer_name) as customer, any_value(channel) as channel,
                   any_value(country_name) as country,
                   date_trunc('month', invoice_date) as month_start,
                   sum(net_sales_eur)::double as net_sales, sum(margin_eur)::double as margin
            from fct_sales inner join dim_customer using (customer_key)
            group by customer_code, date_trunc('month', invoice_date)
        ),
        totals as (
            select customer_code, any_value(customer) as customer, any_value(channel) as channel,
                any_value(country) as country,
                sum(net_sales) filter (where month_start between $1 and $2) as net_sales,
                sum(net_sales) filter (where month_start between $3 and $4) as before,
                sum(margin) filter (where month_start between $1 and $2) as margin
            from monthly group by customer_code
        )
        select customer, channel, country, net_sales,
            100 * (net_sales / before - 1) as change_pct,
            100 * margin / net_sales as margin_pct
        from totals
        where net_sales > 0 and ($5 is null or channel = $5)
        order by net_sales desc
        limit $6
        """,
        p.start,
        p.end,
        p.previous.start,
        p.previous.end,
        channel,
        limit,
    )


def customer_share(p: Period, top: int = 10) -> float:
    """Share of net sales that comes from the largest customers, in percent."""
    return scalar(
        """
        with totals as (
            select customer_code, sum(net_sales_eur) as net_sales
            from fct_sales inner join dim_customer using (customer_key)
            where invoice_date between $1 and $2 group by 1
        )
        select 100 * sum(net_sales) filter (where place <= $3) / sum(net_sales)
        from (select *, row_number() over (order by net_sales desc) as place from totals)
        """,
        p.start,
        p.end,
        top,
    )


def grove_sales(p: Period) -> pd.DataFrame:
    """Net sales per hectare, from bottles followed back to the groves."""
    return query(
        """
        select grove_name, variety, area, hectares,
            sum(sales.net_sales_eur) as net_sales,
            sum(sales.net_sales_eur) / any_value(hectares) as net_sales_per_hectare,
            is_irrigated
        from fct_grove_sales as sales
        inner join dim_grove using (grove_code)
        where month_start between $1 and $2
        group by all
        order by net_sales_per_hectare desc
        """,
        p.start,
        p.end,
    )


# --------------------------------------------------------------------------- stock


def stock_history() -> pd.DataFrame:
    """Extra virgin oil in tanks and bottles at every month end."""
    return query(
        """
        select counted_on, sum(counted_litres) as litres
        from fct_stock_month_end
        where oil_type like 'Extra virgin%'
        group by counted_on
        order by counted_on
        """
    )


def stock_outlook(demand_change_pct: float = 0, harvest_change_pct: float = 0) -> pd.DataFrame:
    """The projection from the pipeline, or a scenario with other demand or harvest."""
    base = query(
        """
        select outlook.month_start, last_day(outlook.month_start) as month_end,
            outlook.harvest_litres, demand.litres, demand.low_litres, demand.high_litres
        from stock_outlook as outlook
        inner join forecast_demand as demand using (month_start)
        order by month_start
        """
    )
    demand, harvest = 1 + demand_change_pct / 100, 1 + harvest_change_pct / 100
    start = float(stock_history().litres.iloc[-1])
    arrivals = base.harvest_litres * harvest
    return pd.DataFrame(
        {
            "month_start": base.month_start,
            "month_end": base.month_end,
            "harvest": arrivals,
            "demand": base.litres * demand,
            "stock": start + (arrivals - base.litres * demand).cumsum(),
            "low": start + (arrivals - base.high_litres * demand).cumsum(),
            "high": start + (arrivals - base.low_litres * demand).cumsum(),
        }
    )


def run_out_date(outlook: pd.DataFrame) -> date | None:
    """The day the projected stock reaches zero, assuming even sales within a month."""
    stock = float(stock_history().litres.iloc[-1])
    for row in outlook.itertuples():
        available = stock + row.harvest
        if row.stock < 0:
            days = (row.month_end - row.month_start).days + 1
            day = int(days * available / row.demand)
            return (row.month_start + pd.Timedelta(days=min(day, days - 1))).date()
        stock = row.stock
    return None


def demand_history() -> pd.DataFrame:
    return query(
        """
        select date_trunc('month', invoice_date)::date as month_start,
               sum(units_ordered * litres_per_unit)::double as litres
        from fct_sales inner join dim_product using (sku)
        where pack != 'Bulk'
        group by 1 order by 1
        """
    )


def demand_forecast() -> pd.DataFrame:
    return query("select * from forecast_demand order by month_start")


def forecast_accuracy() -> pd.DataFrame:
    return query("select * from forecast_accuracy order by score")


# --------------------------------------------------------------------------- data quality


def corrections() -> pd.DataFrame:
    return query("select problem, rule, rows_affected from dq_corrections order by rows_affected desc")


def sales_line_count() -> int:
    return int(scalar("select count(*) from fct_sales"))


def test_results() -> pd.DataFrame:
    return query("select * from dq_tests order by status desc, checked_table, description")


def stock_differences() -> pd.DataFrame:
    """Counted stock against the books, in percent of the books."""
    return query(
        """
        select counted_on, sum(counted_litres) as counted, sum(book_litres) as book,
            100 * (sum(counted_litres) - sum(book_litres)) / sum(book_litres) as difference_pct
        from fct_stock_month_end
        group by counted_on
        order by counted_on
        """
    )
