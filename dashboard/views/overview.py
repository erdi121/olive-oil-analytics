"""How is the business doing, and what changed?"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from metrics import (
    crop_years,
    full_years,
    kpis,
    monthly_sales,
    period,
    price_volume_mix,
    sales_by_channel,
)
from theme import COBALT, INK, STEEL, chart, eur, heading, style, table_switch


def render() -> None:
    title = st.container()
    left, right = st.columns([3, 1], vertical_alignment="bottom")
    with left:
        year = st.segmented_control(
            "Year", full_years(), default=full_years()[-1], required=True, key="overview_year"
        )
    with right:
        table_switch()

    p = period(year)
    now, before = kpis(p), kpis(p.previous)
    comparable = p.previous.year >= 2024
    with title:
        _headline(p, now, before, comparable)
    _tiles(p, now, before, comparable)
    st.space("small")
    _months(p)
    if comparable:
        a, b = st.columns(2, gap="large")
        with a:
            _bridge(p)
        with b:
            _channels(p)


def _headline(p, now, before, comparable) -> None:
    margin = f"{now.margin_pct:.0f}%"
    if not comparable:
        heading(
            f"Net sales were {eur(now.net_sales)} in {p.year}, with a margin of {margin}",
            "This is the first full year in the data, so there is no comparison with a year before.",
        )
        return
    growth = 100 * (now.net_sales / before.net_sales - 1)
    points = now.margin_pct - before.margin_pct
    heading(
        f"Net sales {'rose' if growth >= 0 else 'fell'} {abs(growth):.0f}% to {eur(now.net_sales)}, "
        f"and the margin {'grew' if points >= 0 else 'shrank'} from {before.margin_pct:.0f}% to {margin}",
        _reason(p, now, before),
    )


def _reason(p, now, before) -> str:
    compared = (
        f"All figures cover {p.label.replace(f' {p.year}', '')} and are compared with the same "
        f"months of {p.previous.year}."
        if not p.is_complete
        else f"All figures are compared with {p.previous.year}."
    )
    oil = {
        2025: "The 2024/25 harvest was small, so every litre carried more of the fixed costs. "
        "In autumn the cellar ran low and some orders could not be filled.",
        2026: "The large 2025/26 harvest made each litre cheaper to produce, and nearly all of it "
        "was good enough to sell as extra virgin oil.",
    }
    return f"{oil.get(p.year, '')} {compared}"


def _tiles(p, now, before, comparable) -> None:
    def change(a, b, unit):
        if not comparable:
            return None
        return f"{100 * (a / b - 1):+.0f}%" if unit == "%" else f"{a - b:+.0f} points"

    years = crop_years().set_index("crop_year")
    season = f"{p.year - 1}/{p.year % 100:02d}"
    tiles = st.columns(5)
    tiles[0].metric("Net sales", eur(now.net_sales), change(now.net_sales, before.net_sales, "%"))
    tiles[1].metric("Margin", f"{now.margin_pct:.0f}%", change(now.margin_pct, before.margin_pct, "p"))
    tiles[2].metric("Litres sold", f"{now.litres:,.0f}", change(now.litres, before.litres, "%"))
    tiles[3].metric(
        "Orders filled",
        f"{now.fill_rate_pct:.1f}%",
        change(now.fill_rate_pct, before.fill_rate_pct, "p"),
        help="Units shipped as a share of units ordered.",
    )
    share = years.extra_virgin_pct[season]
    earlier = f"{p.year - 2}/{(p.year - 1) % 100:02d}"
    tiles[4].metric(
        "Extra virgin share",
        f"{share:.0f}%",
        f"{share - years.extra_virgin_pct[earlier]:+.0f} points" if earlier in years.index else None,
        help=f"Share of the oil from the {season} crop that was graded extra virgin. Most of the oil "
        f"sold in {p.year} comes from that crop.",
    )


def _months(p) -> None:
    data = monthly_sales(p.year)
    figure = go.Figure()
    figure.add_bar(
        x=data.month,
        y=data.last_year,
        name=str(p.year - 1),
        marker_color=STEEL,
        hovertemplate=f"<b>€%{{y:,.0f}}</b>  {p.year - 1}<extra></extra>",
    )
    figure.add_bar(
        x=data.month,
        y=data.this_year,
        name=str(p.year),
        marker_color=COBALT,
        hovertemplate=f"<b>€%{{y:,.0f}}</b>  {p.year}<extra></extra>",
    )
    style(figure, 290, legend=True).update_layout(barmode="group", hovermode="x unified", bargap=0.4)
    figure.update_yaxes(tickprefix="€", tickformat="~s", nticks=5)
    chart(
        "Net sales per month",
        "",
        figure,
        data[["month", "this_year", "last_year"]].rename(
            columns={"month": "Month", "this_year": str(p.year), "last_year": str(p.year - 1)}
        ),
        alt=f"Columns of net sales per month in {p.year} next to {p.year - 1}.",
        formats={str(y): st.column_config.NumberColumn(format="€%,.0f") for y in (p.year, p.year - 1)},
    )


def _bridge(p) -> None:
    bridge = price_volume_mix(p)
    names = [str(p.previous.year), "Volume", "Mix", "Price", str(p.year)]
    keys = ["before", "volume", "mix", "price", "after"]
    values = [bridge[k] for k in keys]
    figure = go.Figure(
        go.Waterfall(
            x=names,
            y=values,
            measure=["absolute", "relative", "relative", "relative", "total"],
            connector={"line": {"color": STEEL, "width": 1}},
            increasing={"marker": {"color": COBALT}},
            decreasing={"marker": {"color": "#dc3c3d"}},
            totals={"marker": {"color": STEEL}},
            text=[
                eur(v) if i in (0, 4) else f"{'+' if v >= 0 else '−'}{eur(abs(v))}"
                for i, v in enumerate(values)
            ],
            textposition="outside",
            textfont={"color": INK, "size": 12},
            hovertemplate="<b>€%{y:,.0f}</b>  %{x}<extra></extra>",
        )
    )
    style(figure, 330)
    figure.update_xaxes(type="category")
    figure.update_yaxes(
        tickprefix="€",
        tickformat="~s",
        nticks=5,
        range=[0, 1.16 * max(bridge["before"], bridge["after"])],
    )
    chart(
        "Why net sales changed",
        "Volume: more or fewer litres. Mix: dearer or cheaper products and channels. "
        "Price: the same product in the same channel for more or less.",
        figure,
        pd.DataFrame({"Step": names, "Net sales": values}),
        alt="Waterfall from last year's to this year's net sales through volume, mix and price.",
        formats={"Net sales": st.column_config.NumberColumn(format="€%,.0f")},
    )


def _channels(p) -> None:
    data = sales_by_channel(p).iloc[::-1]
    figure = go.Figure()
    figure.add_bar(
        y=data.channel,
        x=data.last_year,
        name=str(p.previous.year),
        orientation="h",
        marker_color=STEEL,
        hovertemplate=f"<b>€%{{x:,.0f}}</b>  {p.previous.year}<extra></extra>",
    )
    figure.add_bar(
        y=data.channel,
        x=data.this_year,
        name=str(p.year),
        orientation="h",
        marker_color=COBALT,
        text=[eur(v) for v in data.this_year],
        textposition="outside",
        textfont={"color": INK, "size": 12},
        cliponaxis=False,
        hovertemplate=f"<b>€%{{x:,.0f}}</b>  {p.year}<extra></extra>",
    )
    style(figure, 330, legend=True).update_layout(barmode="group", bargap=0.35)
    figure.update_xaxes(visible=False, range=[0, 1.2 * max(data.this_year.max(), data.last_year.max())])
    figure.update_yaxes(tickfont={"color": INK, "size": 13}, ticksuffix="  ", showgrid=False)
    chart(
        "Net sales per channel",
        "Bulk is surplus oil and lower grades, sold by the tanker.",
        figure,
        data.iloc[::-1].rename(
            columns={
                "channel": "Channel",
                "this_year": str(p.year),
                "last_year": str(p.previous.year),
            }
        ),
        alt="Bars of net sales per channel for both years.",
        formats={str(y): st.column_config.NumberColumn(format="€%,.0f") for y in (p.year, p.previous.year)},
    )
