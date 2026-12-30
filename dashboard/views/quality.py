"""What decides whether the oil is extra virgin?"""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st
from metrics import (
    batches,
    crop_years,
    paste_temperature,
    quality_by_waiting_time,
    slot_booking_value,
    temperature_effect,
)
from plotly.subplots import make_subplots
from theme import COBALT, INK, OLIVE, chart, eur, heading, limit_line, style, table_switch


def render() -> None:
    waiting = quality_by_waiting_time().set_index("waiting_time")
    booking = slot_booking_value()
    slow = waiting.extra_virgin_pct["Over 48 h"]
    fast = waiting.extra_virgin_pct[["Under 12 h", "12 to 24 h"]].min()
    heading(
        f"Olives pressed within a day {'always' if fast == 100 else 'almost always'} gave extra virgin "
        f"oil. After two days, only {slow:.0f}% of batches did",
        f"Since October 2025, trucks book a delivery slot. The usual wait fell from "
        f"{booking['hours_before']:.0f} to {booking['hours_after']:.0f} hours, and the share of extra "
        f"virgin oil rose from {booking['share_before']:.0f}% to {booking['share_after']:.0f}%. For the "
        f"2025/26 crop that was worth about {eur(booking['value'])}.",
    )
    table_switch()

    a, b = st.columns(2, gap="large")
    with a:
        _waiting(waiting)
    with b:
        _acidity()
    _seasons()
    _temperature()
    st.html(
        '<p class="note">How the value was estimated: '
        f"{booking['litres']:,.0f} litres of the 2025/26 crop were extra virgin that would have been "
        "virgin at the 2023/24 share. Each litre earns "
        f"€{booking['price_gap']:.2f} more, the 2025 price difference between the two 5 litre tins. "
        "The 2024/25 crop is not used as the comparison, because the pressing line stood still for "
        "four days.</p>"
    )


def _waiting(waiting) -> None:
    data = waiting.reset_index()
    figure = go.Figure(
        go.Bar(
            x=data.waiting_time,
            y=data.extra_virgin_pct,
            marker_color=OLIVE,
            text=[f"{v:.0f}%" for v in data.extra_virgin_pct],
            textposition="outside",
            textfont={"color": INK, "size": 13},
            cliponaxis=False,
            customdata=data.batches,
            hovertemplate="<b>%{y:.1f}%</b>  of %{customdata} batches<extra></extra>",
        )
    )
    style(figure, 320)
    figure.update_yaxes(visible=False, range=[0, 112])
    chart(
        "Batches graded extra virgin",
        "By hours between picking and pressing, all crop years.",
        figure,
        data.rename(
            columns={
                "waiting_time": "Waiting time",
                "batches": "Batches",
                "extra_virgin_pct": "Extra virgin",
            }
        ),
        alt="Columns: the share of extra virgin batches falls sharply after 36 hours of waiting.",
        formats={"Extra virgin": st.column_config.NumberColumn(format="%.1f%%")},
    )


def _acidity() -> None:
    data = batches()
    figure = go.Figure(
        go.Scatter(
            x=data.hours_to_press,
            y=data.acidity_pct,
            mode="markers",
            marker={
                "color": COBALT,
                "size": 8,
                "opacity": 0.55,
                "line": {"color": "#fff", "width": 1},
            },
            customdata=data[["batch_no", "variety", "oil_grade"]],
            hovertemplate="<b>%{y:.2f}%</b> after %{x:.0f} h<br>%{customdata[2]}, %{customdata[1]}"
            "<br>Batch %{customdata[0]}<extra></extra>",
        )
    )
    limit_line(figure, 0.8, "Extra virgin limit 0.8%")
    limit_line(figure, 2.0, "Virgin limit 2.0%")
    style(figure, 320).update_layout(hovermode="closest", hoverdistance=24)
    figure.update_xaxes(ticksuffix=" h", range=[0, data.hours_to_press.max() + 6], dtick=24)
    figure.update_yaxes(ticksuffix="%", range=[0, 5], dtick=1)
    chart(
        "Acidity against waiting time",
        "One dot per pressing batch.",
        figure,
        data[["batch_no", "variety", "hours_to_press", "acidity_pct", "oil_grade"]].rename(
            columns={
                "batch_no": "Batch",
                "variety": "Variety",
                "hours_to_press": "Hours waited",
                "acidity_pct": "Acidity %",
                "oil_grade": "Grade",
            }
        ),
        alt="Scatter plot: acidity rises faster and faster with the hours between picking and pressing.",
    )


def _seasons() -> None:
    data = crop_years()
    st.subheader("Crop years compared", anchor=False)
    st.html(
        '<p class="chart-note">Olive trees carry a heavy crop one year and a light one the next. '
        "2026/27 is still being harvested.</p>"
    )
    st.dataframe(
        data.rename(
            columns={
                "crop_year": "Crop year",
                "olives_t": "Olives",
                "oil_litres": "Oil",
                "oil_yield_pct": "Oil yield",
                "median_hours": "Usual wait",
                "extra_virgin_pct": "Extra virgin",
                "acidity_pct": "Average acidity",
            }
        ),
        hide_index=True,
        width="stretch",
        column_config={
            "Olives": st.column_config.NumberColumn(format="%,.0f t"),
            "Oil": st.column_config.NumberColumn(format="%,.0f l"),
            "Oil yield": st.column_config.NumberColumn(
                format="%.1f%%", help="Kilograms of oil per 100 kg of olives"
            ),
            "Usual wait": st.column_config.NumberColumn(
                format="%.0f h", help="Median hours from picking to pressing"
            ),
            "Extra virgin": st.column_config.ProgressColumn(
                format="%.0f%%", min_value=0, max_value=100, color=OLIVE
            ),
            "Average acidity": st.column_config.NumberColumn(format="%.2f%%"),
        },
    )


def _temperature() -> None:
    data, effect = paste_temperature(), temperature_effect()
    names = {25: "Under 26 °C", 26: "26 to 27 °C", 27: "27 to 28 °C", 28: "Over 28 °C"}
    data["temperature"] = data.degrees.map(names)
    figure = make_subplots(
        cols=2,
        rows=1,
        horizontal_spacing=0.09,
        subplot_titles=("Oil yield, percentage points", "Polyphenols, mg per kg"),
    )
    for col, (column, digits) in enumerate((("yield_difference", 2), ("polyphenol_difference", 0)), 1):
        figure.add_bar(
            x=data.temperature,
            y=data[column],
            marker_color=COBALT,
            col=col,
            row=1,
            text=[f"{v:+.{digits}f}".replace("-", "−") for v in data[column]],
            textposition="outside",
            textfont={"color": INK, "size": 12},
            cliponaxis=False,
            customdata=data.batches,
            hovertemplate=f"<b>%{{y:+.{digits}f}}</b>  over %{{customdata}} batches<extra></extra>",
        )
    style(figure, 300).update_layout(margin={"t": 40})
    figure.update_yaxes(visible=False)
    figure.update_yaxes(range=[-0.5, 0.5], col=1)
    figure.update_yaxes(range=[-30, 34], col=2)
    figure.update_annotations(font={"size": 13, "color": INK}, xanchor="center")
    figure.add_hline(y=0, line={"color": "#c3c9d0", "width": 1})
    chart(
        "A warmer paste gives more oil, but fewer polyphenols",
        f"Every extra degree in the malaxer gives {effect['yield_points']:.2f} points more oil and costs "
        f"{abs(effect['polyphenols']):.0f} mg of polyphenols per kg. Each batch is compared with others of "
        "the same variety, crop year and month.",
        figure,
        data[["temperature", "batches", "yield_difference", "polyphenol_difference"]].rename(
            columns={
                "temperature": "Paste temperature",
                "batches": "Batches",
                "yield_difference": "Oil yield, points",
                "polyphenol_difference": "Polyphenols, mg/kg",
            }
        ),
        alt="Two small column charts: oil yield rises with paste temperature while polyphenols fall.",
    )
