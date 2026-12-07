"""Small Streamlit helpers shared by pages: banners, empty states, column formats."""

from __future__ import annotations

import streamlit as st

from dashboard.fuel_views import attribution, attribution_markdown
from dashboard.view import View

MODE_LABELS: dict[str, str] = {
    "fuel": "Fuel prices – France (real, daily)",
    "books": "Books (sandbox)",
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
    label = st.session_state.get(MODE_KEY, MODE_LABELS["fuel"])
    by_label = {v: k for k, v in MODE_LABELS.items()}
    return by_label.get(label, "fuel")


def _switch_to_simulated() -> None:
    st.session_state[MODE_KEY] = MODE_LABELS["simulated"]


LABEL_HEADER = "Label (fuel · postcode city · station id)"
LABEL_NOTE = (
    "The official file identifies stations by id and address only, so each row is labelled "
    "fuel · postcode city · station id."
)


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
            f"**Data may be out of date.** {view.freshness.stale_message} {view.freshness.text}.",
            icon=":material/schedule:",
        )
    for note in bundle.notes:
        st.info(note, icon=":material/info:")


def filter_caption(view: View) -> None:
    if view.is_filtered:
        st.caption(
            f"Filtered view: {len(view.latest):,} of {len(view.bundle.latest):,} {view.noun}."
        )


def show_attribution(view: View) -> None:
    """Licence Ouverte attribution: source, licence and the publisher's last-update date.
    Rendered under every fuel page."""
    if not view.is_fuel:
        return
    a = attribution(view.report)
    st.divider()
    if a is None:
        st.caption("Source attribution is missing from the fuel report.")
        return
    st.caption(attribution_markdown(a))


def money_column(label: str, view: View | None = None) -> st.column_config.NumberColumn:
    symbol = view.symbol if view else "£"
    decimals = view.settings.price_decimals if view else 2
    return st.column_config.NumberColumn(label, format=f"{symbol}%.{decimals}f")


def pct_column(
    label: str, view: View | None = None, signed: bool = False
) -> st.column_config.NumberColumn:
    d = view.settings.pct_decimals if view else 1
    return st.column_config.NumberColumn(label, format=f"%+.{d}f%%" if signed else f"%.{d}f%%")


def date_column(label: str) -> st.column_config.DateColumn:
    return st.column_config.DateColumn(label, format="YYYY-MM-DD")
