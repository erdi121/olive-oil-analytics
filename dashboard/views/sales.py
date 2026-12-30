"""Where does the company earn money, and where does it lose it?"""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st
from metrics import (
    cost_split,
    customer_share,
    far_orders,
    full_years,
    grove_sales,
    margin_by_order_size,
    period,
    top_customers,
)
from theme import (
    COBALT,
    INK,
    OLIVE,
    STEEL,
    STEEL_DARK,
    STEEL_LIGHT,
    chart,
    eur,
    heading,
    style,
    table_switch,
)

CRITICAL = "#dc3c3d"


def render() -> None:
    orders = far_orders()
    small = orders[orders.net_sales_eur < 500]
    losing = int(small.loses_money.sum())
    heading(
        f"{losing} of {len(small)} small orders from far markets lost money",
        "Freight to Switzerland, the United Kingdom, the United States and Japan has a high minimum "
        f"charge. Orders under €500 from there cost {eur(-small.margin_eur.sum())} more than they brought in "
        "since November 2023. A minimum order of €500 would have avoided that.",
    )
    left, right = st.columns([3, 1], vertical_alignment="bottom")
    with left:
        year = st.segmented_control(
            "Year",
            full_years(),
            default=full_years()[-1],
            required=True,
            key="sales_year",
            help="Applies to everything except the order sizes, which use all years.",
        )
    with right:
        table_switch()
    p = period(year)

    a, b = st.columns(2, gap="large")
    with a:
        _order_size()
    with b:
        _hundred_euro(p)
    _customers(p)
    _groves(p)


def _order_size() -> None:
    data = margin_by_order_size()
    figure = go.Figure(
        go.Bar(
            x=data.order_size,
            y=data.margin_pct,
            marker_color=[CRITICAL if v < 0 else COBALT for v in data.margin_pct],
            text=[f"{v:.0f}%".replace("-", "−") for v in data.margin_pct],
            textposition="outside",
            textfont={"color": INK, "size": 13},
            cliponaxis=False,
            customdata=data[["orders", "losing_money"]],
            hovertemplate="<b>%{y:.0f}%</b> margin<br>%{customdata[1]} of %{customdata[0]} orders lost money"
            "<extra></extra>",
        )
    )
    style(figure, 320)
    figure.update_yaxes(visible=False, range=[-118, 55])
    figure.add_hline(y=0, line={"color": "#c3c9d0", "width": 1})
    figure.update_xaxes(side="bottom", linecolor="#ffffff")
    chart(
        "Margin by order size, far markets",
        "All export orders to Switzerland, the UK, the US and Japan since November 2023.",
        figure,
        data.rename(
            columns={
                "order_size": "Order size",
                "orders": "Orders",
                "net_sales": "Net sales",
                "margin": "Margin",
                "losing_money": "Orders losing money",
                "margin_pct": "Margin %",
            }
        ),
        alt="Columns: margin is deeply negative for orders under 250 euro and positive from 500 euro.",
        formats={
            "Net sales": st.column_config.NumberColumn(format="€%,.0f"),
            "Margin": st.column_config.NumberColumn(format="€%,.0f"),
            "Margin %": st.column_config.NumberColumn(format="%.0f%%"),
        },
    )


def _hundred_euro(p) -> None:
    data = cost_split(p).iloc[::-1]
    parts = [
        ("oil", "Oil", STEEL_DARK, "#fff"),
        ("packaging", "Packaging", STEEL, INK),
        ("freight", "Freight", STEEL_LIGHT, INK),
        ("margin", "Margin", COBALT, "#fff"),
    ]
    figure = go.Figure()
    for column, name, colour, ink in parts:
        figure.add_bar(
            y=data.channel,
            x=data[column],
            name=name,
            orientation="h",
            marker={"color": colour, "line": {"color": "#fff", "width": 2}},
            text=[f"{v:.0f}" if v >= 5 else "" for v in data[column]],
            textposition="inside",
            insidetextanchor="middle",
            textangle=0,
            textfont={"color": ink, "size": 13},
            hovertemplate=f"<b>€%{{x:.1f}}</b>  {name}<extra></extra>",
        )
    style(figure, 320, legend=True).update_layout(barmode="stack", bargap=0.42, barcornerradius=0)
    figure.update_xaxes(visible=False)
    figure.update_yaxes(tickfont={"color": INK, "size": 13}, ticksuffix="  ", showgrid=False)
    chart(
        "What is left of €100 of sales",
        f"By channel, {p.label}. Bulk sales are left out.",
        figure,
        data.iloc[::-1].rename(
            columns={
                "channel": "Channel",
                "net_sales": "Net sales",
                "oil": "Oil",
                "packaging": "Packaging",
                "freight": "Freight",
                "margin": "Margin",
            }
        ),
        alt="Stacked bars per channel: oil, packaging, freight and margin in every 100 euro of sales.",
        formats={
            "Net sales": st.column_config.NumberColumn(format="€%,.0f"),
            **{
                c: st.column_config.NumberColumn(format="€%.1f")
                for c in ("Oil", "Packaging", "Freight", "Margin")
            },
        },
    )


def _customers(p) -> None:
    st.subheader("Largest customers", anchor=False)
    st.html(
        f'<p class="chart-note">{p.label}, compared with the same months of {p.previous.year}. '
        f"The ten largest bring in {customer_share(p):.0f}% of net sales.</p>"
    )
    data = top_customers(p)
    st.dataframe(
        data.rename(
            columns={
                "customer": "Customer",
                "channel": "Channel",
                "country": "Country",
                "net_sales": "Net sales",
                "change_pct": "Change",
                "margin_pct": "Margin",
            }
        ),
        hide_index=True,
        width="stretch",
        height="content",
        placeholder="New",
        column_config={
            "Net sales": st.column_config.NumberColumn(format="€%,.0f"),
            "Change": st.column_config.NumberColumn(format="%+.0f%%"),
            "Margin": st.column_config.NumberColumn(format="%.0f%%"),
        },
    )


def _groves(p) -> None:
    data = grove_sales(p).iloc[::-1]
    figure = go.Figure(
        go.Bar(
            y=data.grove_name,
            x=data.net_sales_per_hectare,
            orientation="h",
            marker_color=OLIVE,
            text=[f"€{v:,.0f}" for v in data.net_sales_per_hectare],
            textposition="outside",
            textfont={"color": INK, "size": 12},
            cliponaxis=False,
            customdata=data[["variety", "area", "hectares", "net_sales"]],
            hovertemplate="<b>€%{x:,.0f}</b> per hectare<br>%{customdata[0]}, %{customdata[1]}<br>"
            "€%{customdata[3]:,.0f} from %{customdata[2]} ha<extra></extra>",
        )
    )
    style(figure, 460).update_layout(bargap=0.38)
    figure.update_xaxes(visible=False, range=[0, 1.2 * data.net_sales_per_hectare.max()])
    figure.update_yaxes(tickfont={"color": INK, "size": 13}, ticksuffix="  ", showgrid=False)
    chart(
        "Net sales per hectare of olive grove",
        "Every bottle sold is followed back through its lot, tank and pressing batch to the groves.",
        figure,
        data.iloc[::-1][
            ["grove_name", "variety", "area", "hectares", "net_sales", "net_sales_per_hectare"]
        ].rename(
            columns={
                "grove_name": "Grove",
                "variety": "Variety",
                "area": "Area",
                "hectares": "Hectares",
                "net_sales": "Net sales",
                "net_sales_per_hectare": "Per hectare",
            }
        ),
        alt="Ranked bars of net sales per hectare for the sixteen groves.",
        formats={
            "Net sales": st.column_config.NumberColumn(format="€%,.0f"),
            "Per hectare": st.column_config.NumberColumn(format="€%,.0f"),
        },
    )
