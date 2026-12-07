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
from dashboard.ui import MODE_KEY, MODE_LABELS, selected_mode, show_attribution, show_banners
from dashboard.view import build_view

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

st.set_page_config(
    page_title="Price & Stock Dashboard", page_icon=":material/monitoring:", layout="wide"
)


def build_pages(is_fuel: bool) -> list:
    """Same page files in every mode; fuel gets fuel wording and the station map."""
    pages = [
        st.Page(
            "app_pages/overview.py", title="Overview", icon=":material/dashboard:", default=True
        ),
        st.Page("app_pages/quality.py", title="Data quality", icon=":material/verified:"),
        st.Page("app_pages/movement.py", title="Price movement", icon=":material/trending_up:"),
        st.Page(
            "app_pages/stock.py",
            title="Fuel outages" if is_fuel else "Stock alerts",
            icon=":material/inventory_2:",
        ),
        st.Page(
            "app_pages/categories.py",
            title="Fuel types" if is_fuel else "Categories",
            icon=":material/category:",
        ),
    ]
    if is_fuel:  # books have no locations
        pages.append(st.Page("app_pages/map.py", title="Station map", icon=":material/map:"))
    pages.append(st.Page("app_pages/download.py", title="Download", icon=":material/download:"))
    return pages


# The radio's value from the previous run decides the page titles (fuel is the default).
mode = selected_mode()
nav = st.navigation(build_pages(CFG.modes[mode].kind == "fuel"))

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

settings = CFG.modes[mode]
is_fuel = settings.kind == "fuel"
# Fuel prices are around €1–2 per litre, so the slider moves in cents; books move in pounds.
price_step = 0.01 if is_fuel else 1.0
opts = filter_options(bundle.latest, step=price_step)
with st.sidebar:
    st.subheader("Filters")
    categories = st.multiselect(
        "Fuel type" if is_fuel else "Category",
        opts.categories,
        key=f"cat_{mode}",
        placeholder="All fuel types" if is_fuel else "All categories",
    )
    departments: list[str] = []
    if is_fuel:
        departments = st.multiselect(
            "Department", opts.departments, key=f"dept_{mode}", placeholder="All departments"
        )
    price_range: tuple[float, float] | None = None
    if opts.price_floor < opts.price_ceil:
        unit = f"{settings.currency_symbol}/L" if is_fuel else settings.currency_symbol
        price_range = st.slider(
            f"Price range ({unit})",
            min_value=opts.price_floor,
            max_value=opts.price_ceil,
            value=(opts.price_floor, opts.price_ceil),
            step=price_step,
            format="%.2f" if is_fuel else "%.0f",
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
    departments=tuple(departments),
)
view = build_view(bundle, filters, pd.Timestamp.now(tz="UTC"), settings)
st.session_state["view"] = view

with st.sidebar:
    st.divider()
    st.caption(view.freshness.text)
    if view.freshness.is_stale:
        st.warning("Data may be out of date.", icon=":material/schedule:")
    st.button(
        "Refresh data",
        on_click=refresh,
        icon=":material/refresh:",
        help="Download the latest files now instead of waiting for the hourly cache.",
    )

show_banners(view)
try:
    nav.run()
finally:
    # Under every fuel page, even one that stops early (Licence Ouverte attribution).
    show_attribution(view)
