"""Kodra Estate dashboard. Start it with `streamlit run dashboard/app.py`."""

from __future__ import annotations

from pathlib import Path

import streamlit as st
from metrics import as_of
from theme import STYLE
from views import data_quality, overview, quality, sales, stock

STATIC = Path(__file__).parent / "static"

st.set_page_config(page_title="Kodra Estate", page_icon=str(STATIC / "mark.svg"), layout="wide")
st.html(STYLE)
st.logo(str(STATIC / "logo.svg"), size="large")

page = st.navigation(
    [
        st.Page(overview.render, title="Overview", url_path="overview", default=True),
        st.Page(quality.render, title="Harvest and quality", url_path="quality"),
        st.Page(sales.render, title="Sales and margin", url_path="sales"),
        st.Page(stock.render, title="Stock outlook", url_path="stock"),
        st.Page(data_quality.render, title="Data quality", url_path="data-quality"),
    ],
    position="top",
)
page.run()

st.space("small")
st.caption(f"Data to {as_of():%d %B %Y}. Kodra Estate is an invented company and all data is simulated.")
