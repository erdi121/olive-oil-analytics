"""Does the oil last until the next harvest?"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from metrics import (
    demand_forecast,
    demand_history,
    forecast_accuracy,
    run_out_date,
    stock_history,
    stock_outlook,
)
from theme import (
    COBALT,
    COBALT_WASH,
    INK,
    INK_SOFT,
    OLIVE,
    chart,
    day_text,
    heading,
    style,
    table_switch,
)


def render() -> None:
    title = st.container()
    left, middle, right = st.columns([2, 2, 1.3], gap="large", vertical_alignment="bottom")
    with left:
        demand = st.slider(
            "Demand, compared with the forecast", -30, 30, 0, 5, format="%+d%%", key="demand_change"
        )
    with middle:
        harvest = st.slider(
            "Rest of the harvest, compared with the estimate",
            -50,
            50,
            0,
            10,
            format="%+d%%",
            key="harvest_change",
        )
    with right:
        table_switch()
    outlook = stock_outlook(demand, harvest)
    with title:
        _headline(outlook, scenario=bool(demand or harvest))
    _stock(outlook)
    a, b = st.columns([1.5, 1], gap="large")
    with a:
        _demand()
    with b:
        _accuracy()


def _headline(outlook: pd.DataFrame, scenario: bool) -> None:
    day = run_out_date(outlook)
    last = outlook.iloc[-1]
    prefix = "In this scenario, extra" if scenario else "Extra"
    if day is None:
        heading(
            f"{prefix} virgin oil lasts until the next harvest",
            f"About {round(last.stock, -2):,.0f} litres are left at the end of September 2027. Picking "
            "starts again in October.",
        )
        return
    heading(
        f"{prefix} virgin oil runs out around {day_text(day)}, before the new harvest",
        f"By the end of September, about {round(-last.stock, -2):,.0f} litres are missing. The first new oil "
        "arrives in October and is bottled from November. The 2026/27 crop is a light one, while "
        "customers keep ordering more.",
    )


def _stock(outlook: pd.DataFrame) -> None:
    history = stock_history()
    history = history[history.counted_on >= history.counted_on.iloc[-1] - pd.DateOffset(months=24)]
    joined_x = pd.concat([history.counted_on.iloc[-1:], outlook.month_end])
    start = history.litres.iloc[-1]

    def joined(column: str) -> list[float]:
        return [start, *outlook[column].clip(lower=0)]

    figure = go.Figure()
    figure.add_scatter(
        x=joined_x,
        y=joined("high"),
        mode="lines",
        line={"width": 0},
        hoverinfo="skip",
        showlegend=False,
    )
    figure.add_scatter(
        x=joined_x,
        y=joined("low"),
        mode="lines",
        line={"width": 0},
        fill="tonexty",
        fillcolor=COBALT_WASH,
        name="Likely range",
        hoverinfo="skip",
    )
    figure.add_scatter(
        x=history.counted_on,
        y=history.litres,
        mode="lines",
        line={"color": OLIVE, "width": 2.5},
        name="Counted stock",
        hovertemplate="<b>%{y:,.0f} l</b> counted<extra></extra>",
    )
    figure.add_scatter(
        x=joined_x,
        y=joined("stock"),
        mode="lines",
        line={"color": COBALT, "width": 2.5, "dash": "7px,4px"},
        name="Projected stock",
        hovertemplate="<b>%{y:,.0f} l</b> projected<extra></extra>",
    )
    style(figure, 360, legend=True).update_layout(hovermode="x unified")
    figure.update_xaxes(tickformat="%b %Y", dtick="M4", hoverformat="End of %B %Y")
    figure.update_yaxes(tickformat=",.0f", rangemode="tozero", nticks=6)
    day = run_out_date(outlook)
    if day:
        figure.add_scatter(
            x=[pd.Timestamp(day)],
            y=[0],
            mode="markers",
            showlegend=False,
            hoverinfo="skip",
            marker={"color": "#dc3c3d", "size": 11, "line": {"color": "#fff", "width": 2}},
            cliponaxis=False,
        )
        figure.add_annotation(
            x=pd.Timestamp(day),
            y=0,
            text=f"Empty around {day.day} {day:%B}",
            showarrow=True,
            arrowhead=0,
            arrowcolor=INK_SOFT,
            arrowwidth=1,
            ax=-72,
            ay=-17,
            xanchor="right",
            standoff=7,
            font={"color": INK, "size": 13},
            bgcolor="#ffffff",
        )
    table = pd.concat(
        [
            history.rename(columns={"counted_on": "Month end", "litres": "Counted"}),
            outlook[["month_end", "harvest", "demand", "stock", "low", "high"]].rename(
                columns={
                    "month_end": "Month end",
                    "harvest": "New oil",
                    "demand": "Demand",
                    "stock": "Projected",
                    "low": "Low",
                    "high": "High",
                }
            ),
        ]
    )
    chart(
        "Extra virgin oil in tanks and bottles, litres",
        "The range adds up the monthly forecast ranges, so it is wide on purpose.",
        figure,
        table,
        alt="Line of counted stock over two years, continued by a dashed projection that reaches zero.",
        formats={
            "Month end": st.column_config.DateColumn(format="D MMM YYYY"),
            **{
                c: st.column_config.NumberColumn(format="%,.0f")
                for c in ("Counted", "New oil", "Demand", "Projected", "Low", "High")
            },
        },
    )


def _demand() -> None:
    history, forecast = demand_history(), demand_forecast()
    figure = go.Figure()
    figure.add_bar(
        x=history.month_start,
        y=history.litres,
        marker_color=OLIVE,
        name="Ordered",
        hovertemplate="<b>%{y:,.0f} l</b> ordered<extra></extra>",
    )
    figure.add_bar(
        x=forecast.month_start,
        y=forecast.litres,
        marker_color=COBALT,
        name="Forecast",
        error_y={
            "type": "data",
            "symmetric": False,
            "array": forecast.high_litres - forecast.litres,
            "arrayminus": forecast.litres - forecast.low_litres,
            "color": INK_SOFT,
            "thickness": 1.2,
            "width": 0,
        },
        customdata=forecast[["low_litres", "high_litres"]],
        hovertemplate="<b>%{y:,.0f} l</b> forecast<br>likely %{customdata[0]:,.0f} to %{customdata[1]:,.0f}"
        "<extra></extra>",
    )
    style(figure, 320, legend=True).update_layout(bargap=0.3, barcornerradius=3)
    figure.update_xaxes(tickformat="%b %Y", dtick="M6", hoverformat="%B %Y")
    figure.update_yaxes(tickformat=",.0f", nticks=6)
    chart(
        "Bottled oil ordered per month, litres",
        "Orders, not shipments: in autumn 2025 customers wanted more than was in stock.",
        figure,
        pd.concat(
            [
                history.rename(columns={"month_start": "Month", "litres": "Ordered"}),
                forecast[["month_start", "litres", "low_litres", "high_litres"]].rename(
                    columns={
                        "month_start": "Month",
                        "litres": "Forecast",
                        "low_litres": "Low",
                        "high_litres": "High",
                    }
                ),
            ]
        ),
        alt="Columns of litres ordered per month since November 2023, followed by ten forecast months.",
        formats={
            "Month": st.column_config.DateColumn(format="MMM YYYY"),
            **{
                c: st.column_config.NumberColumn(format="%,.0f")
                for c in ("Ordered", "Forecast", "Low", "High")
            },
        },
    )


def _accuracy() -> None:
    st.subheader("Why this forecast", anchor=False)
    st.html(
        '<p class="chart-note">Each model had to forecast from nine points in the past, up to six months '
        "ahead. The one with the lowest sum of average miss and bias is used, because a forecast that is "
        "always too low empties the cellar.</p>"
    )
    st.dataframe(
        forecast_accuracy()[["model", "wape_pct", "bias_pct"]].rename(
            columns={"model": "Model", "wape_pct": "Average miss", "bias_pct": "Bias"}
        ),
        hide_index=True,
        width="stretch",
        column_config={
            "Average miss": st.column_config.NumberColumn(
                format="%.1f%%", help="WAPE: all misses divided by the real demand"
            ),
            "Bias": st.column_config.NumberColumn(
                format="%+.1f%%", help="Below zero: the model forecasts too little"
            ),
        },
    )
