"""Can the numbers be trusted?"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from metrics import corrections, sales_line_count, stock_differences, test_results
from theme import COBALT, chart, heading, style, table_switch


def render() -> None:
    fixes, tests = corrections(), test_results()
    failed = tests[tests.status != "pass"]
    problems = fixes[fixes.rows_affected > 0]
    if failed.empty:
        statement = f"All {len(tests)} data checks passed in the last run"
    else:
        statement = f"{len(failed)} of {len(tests)} data checks need attention"
    heading(
        statement,
        f"The source files contained {len(problems)} kinds of problems. Each one is corrected by a written "
        "rule, and the original value stays in the raw layer of the warehouse. The rules below show how "
        f"many rows they touched. {sales_line_count():,} sales lines remain after cleaning.",
    )
    table_switch()
    st.subheader("What was corrected", anchor=False)
    st.dataframe(
        fixes.rename(columns={"problem": "Problem", "rule": "Rule", "rows_affected": "Rows"}),
        hide_index=True,
        width="stretch",
        height="content",
        column_config={"Rows": st.column_config.NumberColumn(format="%,d", width="small")},
    )
    a, b = st.columns(2, gap="large")
    with a:
        _stock_check()
    with b:
        _tests(tests)


def _stock_check() -> None:
    data = stock_differences()
    figure = go.Figure(
        go.Bar(
            x=data.counted_on,
            y=data.difference_pct,
            marker_color=COBALT,
            customdata=data[["counted", "book"]],
            hovertemplate="<b>%{y:+.2f}%</b><br>counted %{customdata[0]:,.0f} l, books %{customdata[1]:,.0f}"
            "<extra></extra>",
        )
    )
    style(figure, 330).update_layout(bargap=0.3, barcornerradius=2)
    figure.update_xaxes(tickformat="%b %Y", dtick="M6", hoverformat="End of %B %Y", linecolor="#ffffff")
    figure.update_yaxes(ticksuffix="%", range=[-1.05, 1.05], tickvals=[-1, -0.5, 0, 0.5, 1])
    figure.add_hline(y=0, line={"color": "#c3c9d0", "width": 1})
    chart(
        "Counted stock against the books",
        "The cellar is measured by hand at every month end. A gap over 1% raises a warning.",
        figure,
        data.rename(
            columns={
                "counted_on": "Month end",
                "counted": "Counted",
                "book": "Books",
                "difference_pct": "Difference",
            }
        ),
        alt="Small columns: the counted stock is never more than about 0.1% away from the books.",
        formats={
            "Month end": st.column_config.DateColumn(format="D MMM YYYY"),
            "Counted": st.column_config.NumberColumn(format="%,.0f"),
            "Books": st.column_config.NumberColumn(format="%,.0f"),
            "Difference": st.column_config.NumberColumn(format="%+.2f%%"),
        },
    )


def _tests(tests: pd.DataFrame) -> None:
    st.subheader("Checks in the last run", anchor=False)
    st.html(
        '<p class="chart-note">They run on every build. If one fails, the dashboard data is not replaced.</p>'
    )
    st.dataframe(
        tests[["description", "checked_table", "status"]].rename(
            columns={"description": "Check", "checked_table": "Table", "status": "Result"}
        ),
        hide_index=True,
        width="stretch",
        height=330,
        column_config={"Result": st.column_config.TextColumn(width="small")},
    )
