"""Small Streamlit helpers shared by pages: banners, empty states, column formats."""

from __future__ import annotations

import streamlit as st

from dashboard.view import View

MODE_LABELS: dict[str, str] = {
    "books": "Real data (live, updated daily)",
    "simulated": "Simulated demo",
}
MODE_KEY = "mode_choice"

SIMULATED_BANNER = (
    "**SIMULATED DATA:** random changes applied to a copy of real data, to show what the "
    "dashboard looks like on a site whose prices move."
)
STATIC_SITE = (
    "The source, books.toscrape.com, is a static practice site: its real prices and stock "
    "never change."
)


def current_view() -> View:
    return st.session_state["view"]


def selected_mode() -> str:
    label = st.session_state.get(MODE_KEY, MODE_LABELS["books"])
    return "simulated" if label == MODE_LABELS["simulated"] else "books"


def _switch_to_simulated() -> None:
    st.session_state[MODE_KEY] = MODE_LABELS["simulated"]


def empty_state(view: View, message: str, key: str) -> None:
    """Explain an empty result. In books mode, explain the static site and offer the demo."""
    if view.is_books:
        st.info(f"{message} {STATIC_SITE}", icon=":material/info:")
        st.button(
            "Switch to simulated demo",
            key=f"switch_{key}",
            on_click=_switch_to_simulated,
            icon=":material/science:",
        )
    else:
        st.info(message, icon=":material/info:")


def show_banners(view: View) -> None:
    """Top-of-page banners, shown on every page."""
    bundle = view.bundle
    if bundle.mode == "simulated":
        st.warning(SIMULATED_BANNER, icon=":material/science:")
    if bundle.source == "fallback":
        snapshot_date = bundle.latest["run_date"].max()
        st.error(
            "**Live data unavailable.** The numbers below come from a small snapshot "
            f"bundled with the app, taken {snapshot_date:%Y-%m-%d}. "
            "Live data is retried every few minutes.",
            icon=":material/cloud_off:",
        )
        with st.expander("Why live data couldn't be used"):
            for problem in bundle.problems:
                st.markdown(f"- {problem}")
    if view.freshness.is_stale:
        st.warning(
            f"**Data may be out of date.** The latest run is "
            f"{view.freshness.age_hours:.0f} hours old (the scraper normally runs daily). "
            f"{view.freshness.text}.",
            icon=":material/schedule:",
        )
    for note in bundle.notes:
        st.info(note, icon=":material/info:")


def filter_caption(view: View) -> None:
    if view.is_filtered:
        st.caption(f"Filtered view: {len(view.latest)} of {len(view.bundle.latest)} products.")


def money_column(label: str) -> st.column_config.NumberColumn:
    return st.column_config.NumberColumn(label, format="£%.2f")


def pct_column(label: str, signed: bool = False) -> st.column_config.NumberColumn:
    return st.column_config.NumberColumn(label, format="%+.1f%%" if signed else "%.1f%%")


def date_column(label: str) -> st.column_config.DateColumn:
    return st.column_config.DateColumn(label, format="YYYY-MM-DD")
