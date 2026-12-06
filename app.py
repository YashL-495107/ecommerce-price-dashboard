"""Entry point: sidebar (mode, filters, freshness, refresh), banners, page navigation.

Run locally:  streamlit run app.py
"""

from __future__ import annotations

import logging

import pandas as pd
import streamlit as st

from dashboard.cache import CFG, get_bundle, refresh
from dashboard.filters import Filters, filter_options
from dashboard.loaders import DataUnavailableError
from dashboard.ui import MODE_KEY, MODE_LABELS, selected_mode, show_banners
from dashboard.view import build_view

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

st.set_page_config(
    page_title="Price & Stock Dashboard", page_icon=":material/monitoring:", layout="wide"
)

PAGES = [
    st.Page("app_pages/overview.py", title="Overview", icon=":material/dashboard:", default=True),
    st.Page("app_pages/quality.py", title="Data quality", icon=":material/verified:"),
    st.Page("app_pages/movement.py", title="Price movement", icon=":material/trending_up:"),
    st.Page("app_pages/stock.py", title="Stock alerts", icon=":material/inventory_2:"),
    st.Page("app_pages/categories.py", title="Categories", icon=":material/category:"),
    st.Page("app_pages/download.py", title="Download", icon=":material/download:"),
]
nav = st.navigation(PAGES)

with st.sidebar:
    st.radio("Data mode", list(MODE_LABELS.values()), key=MODE_KEY)
mode = selected_mode()

try:
    bundle = get_bundle(mode)
except DataUnavailableError as exc:
    st.error(
        "**No data could be loaded**, neither live nor from the bundled snapshot. "
        "Try **Refresh data** in a few minutes.",
        icon=":material/error:",
    )
    for problem in exc.problems:
        st.markdown(f"- {problem}")
    st.sidebar.button("Refresh data", on_click=refresh, icon=":material/refresh:")
    st.stop()

opts = filter_options(bundle.latest)
with st.sidebar:
    st.subheader("Filters")
    categories = st.multiselect(
        "Category", opts.categories, key=f"cat_{mode}", placeholder="All categories"
    )
    price_range: tuple[float, float] | None = None
    if opts.price_floor < opts.price_ceil:
        price_range = st.slider(
            "Price range (£)",
            min_value=opts.price_floor,
            max_value=opts.price_ceil,
            value=(opts.price_floor, opts.price_ceil),
            step=1.0,
            key=f"price_{mode}",
        )
    statuses = st.multiselect(
        "Stock status", opts.statuses, key=f"stock_{mode}", placeholder="All statuses"
    )

full_range = price_range is None or price_range == (opts.price_floor, opts.price_ceil)
filters = Filters(
    categories=tuple(categories),
    price_min=None if full_range else price_range[0],
    price_max=None if full_range else price_range[1],
    statuses=tuple(statuses),
)
view = build_view(bundle, filters, pd.Timestamp.now(tz="UTC"), CFG.stale_after_hours)
st.session_state["view"] = view

with st.sidebar:
    st.divider()
    st.caption(view.freshness.text)
    if view.freshness.is_stale:
        st.warning("Data is more than 36 hours old.", icon=":material/schedule:")
    st.button(
        "Refresh data",
        on_click=refresh,
        icon=":material/refresh:",
        help="Download the latest files now instead of waiting for the hourly cache.",
    )

show_banners(view)
nav.run()
