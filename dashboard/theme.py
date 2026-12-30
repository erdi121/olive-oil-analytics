"""Colours and shared page elements.

Cobalt is the colour of the glasses used to taste olive oil: they hide the colour of the oil,
so it cannot influence the taster. It marks what the reader should look at. Olive, amber and
rust always stand for the three oil grades.

The categorical colours were checked for colour-blind readers and for contrast on white.
"""

from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

COBALT = "#2347b5"
COBALT_WASH = "rgba(35, 71, 181, 0.12)"
OLIVE = "#5a8f14"
AMBER = "#eda11c"
RUST = "#a63d2f"
INK = "#18203a"
INK_SOFT = "#5b6475"
STEEL = "#b4bcc6"
STEEL_LIGHT = "#d5dbe1"
STEEL_DARK = "#8b95a3"
GRID = "#e6e9ed"
AXIS = "#c3c9d0"

STYLE = """
<style>
  .block-container { max-width: 1120px; padding-top: 4.5rem; padding-bottom: 4rem; }
  h1 { font-stretch: 108%; line-height: 1.16 !important; letter-spacing: -0.012em;
       max-width: 27em; padding-bottom: 0.35rem !important; text-wrap: balance; }
  h2 { font-stretch: 104%; line-height: 1.25 !important; padding-bottom: 0.1rem !important; }
  .lead { font-size: 1.06rem; line-height: 1.55; color: #3b4456; max-width: 44em;
          margin-bottom: 0.4rem; }
  .note { font-size: 0.9rem; line-height: 1.5; color: #5b6475; max-width: 46em; }
  .chart-note { font-size: 0.92rem; line-height: 1.45; color: #5b6475; margin: -0.75rem 0 0; }
  [data-testid="stMetric"] { border-left: 2px solid #d9dee4; padding-left: 0.95rem; }
  [data-testid="stMetricLabel"] p { font-size: 0.92rem; color: #5b6475; }
  [data-testid="stMetricValue"] { font-stretch: 104%; line-height: 1.25; }
</style>
"""


def eur(value: float) -> str:
    """1587487 becomes '€1.59M', 66993 becomes '€67,000'."""
    if abs(value) >= 1_000_000:
        return f"€{value / 1_000_000:.2f}M"
    if abs(value) >= 10_000:
        return f"€{round(value, -3):,.0f}"
    return f"€{value:,.0f}"


def day_text(day: date) -> str:
    """'3 September 2027', with spaces that never break over two lines."""
    return f"{day.day}\u00a0{day:%B}\u00a0{day:%Y}"


def heading(statement: str, lead: str) -> None:
    """Every page opens with its answer, followed by the reason."""
    st.title(statement, anchor=False)
    st.html(f'<p class="lead">{lead}</p>')


def chart(
    title: str,
    note: str,
    figure: go.Figure,
    table: pd.DataFrame,
    *,
    alt: str,
    formats: dict[str, object] | None = None,
) -> None:
    """Draw a chart, or its numbers when the reader has switched to tables."""
    st.subheader(title, anchor=False)
    if note:
        st.html(f'<p class="chart-note">{note}</p>')
    if st.session_state.get("as_tables"):
        st.dataframe(table, hide_index=True, width="stretch", column_config=formats)
    else:
        st.plotly_chart(figure, width="stretch", theme=None, config={"displayModeBar": False}, alt=alt)


def table_switch() -> None:
    st.toggle("Show numbers as tables", key="as_tables")


def style(figure: go.Figure, height: int = 300, *, legend: bool = False) -> go.Figure:
    figure.update_layout(
        height=height,
        margin={"l": 4, "r": 12, "t": 34 if legend else 12, "b": 4},
        font={"family": "Archivo, system-ui, sans-serif", "size": 13, "color": INK_SOFT},
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        showlegend=legend,
        legend={
            "orientation": "h",
            "x": 0,
            "y": 1.02,
            "yanchor": "bottom",
            "xanchor": "left",
            "traceorder": "normal",
            "itemclick": False,
            "itemdoubleclick": False,
        },
        hoverlabel={
            "bgcolor": "#ffffff",
            "bordercolor": AXIS,
            "font": {"family": "Archivo, system-ui, sans-serif", "size": 13, "color": INK},
        },
        bargap=0.45,
        bargroupgap=0.08,
        barcornerradius=4,
        separators=".,",
    )
    figure.update_xaxes(
        showgrid=False,
        linecolor=AXIS,
        ticks="",
        zeroline=False,
        fixedrange=True,
        title=None,
        automargin=True,
    )
    figure.update_yaxes(
        gridcolor=GRID,
        linecolor="#ffffff",
        ticks="",
        zeroline=False,
        fixedrange=True,
        title=None,
        automargin=True,
    )
    return figure


def limit_line(figure: go.Figure, value: float, text: str) -> None:
    """A dashed line for a limit, with its name above the left end."""
    figure.add_hline(y=value, line={"color": INK_SOFT, "width": 1.5, "dash": "6px,4px"})
    figure.add_annotation(
        text=text,
        xref="paper",
        x=0.01,
        xanchor="left",
        y=value,
        yanchor="bottom",
        showarrow=False,
        font={"color": INK, "size": 12},
        bgcolor="rgba(255,255,255,0.85)",
    )
