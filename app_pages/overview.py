"""Overview: headline KPIs and how much each run tracked."""

import streamlit as st

from dashboard.charts import products_per_run_chart
from dashboard.fuel_views import HEADLINE_FUEL, compute_fuel_kpis, median_per_fuel, prices_per_day
from dashboard.transforms import compute_kpis, products_per_run
from dashboard.ui import current_view, empty_state, filter_caption

STATUS_TEXT = {"PASS": "✅ PASS", "SKIPPED": "⚠️ SKIPPED", "FAIL": "❌ FAIL"}

view = current_view()
st.title("Overview")
filter_caption(view)


def fuel_overview() -> None:
    k = compute_fuel_kpis(view.latest, view.changes, view.report)
    row1 = st.columns(3)
    row1[0].metric(
        "Station prices tracked",
        f"{k.prices_tracked:,}",
        help=f"One row per station and fuel: {k.stations:,} stations in "
        f"{k.departments} departments.",
    )
    row1[1].metric(
        f"Median {HEADLINE_FUEL} price",
        view.price(k.median_headline),
        help=f"Median over stations with a {HEADLINE_FUEL} price in the latest file. "
        "Fuels are never averaged together; see the row below for each fuel.",
    )
    row1[2].metric(
        "% available (in stock)",
        view.pct(k.pct_available),
        help="Share of station + fuel rows the official file lists as IN_STOCK.",
    )
    row2 = st.columns(3)
    row2[0].metric("Price changes (latest run)", f"{k.price_changes:,}")
    row2[1].metric(
        "Anomalies (latest run)",
        f"{k.anomalies:,}",
        help="Rows the pipeline flagged, e.g. a price move of more than 20% since the "
        "previous day.",
    )
    row2[2].metric(
        "Last run status",
        STATUS_TEXT.get(k.status, k.status),
        help="PASS: published. SKIPPED: the official file wasn't usable yet, retried next "
        "morning. FAIL: a quality check failed. See Data quality.",
    )
    if view.is_filtered:
        st.caption("KPIs use the current filters; the run status covers the whole run.")

    st.subheader("Median price per fuel (€/L)")
    medians = median_per_fuel(view.latest)
    if medians.empty:
        st.info("No priced rows match the current filters.", icon=":material/info:")
    else:
        cols = st.columns(len(medians))
        for col, row in zip(cols, medians.itertuples(), strict=True):
            col.metric(
                str(row.category),
                view.money(row.median),
                help=f"Median of {row.prices:,} station prices.",
            )
        st.caption(
            "Medians over stations that have a price for that fuel (out-of-stock rows have none)."
        )

    st.subheader("Prices tracked per day")
    per_day = prices_per_day(view.history)
    if per_day.empty:
        st.info("No history for the current filters.", icon=":material/info:")
    else:
        st.altair_chart(
            products_per_run_chart(
                per_day, y_title="Station prices", x_title="Day the official file covers"
            ),
            width="stretch",
        )
        st.caption(
            f"{len(per_day)} daily file(s) loaded. Out-of-stock rows have no price and "
            "aren't counted."
        )


def books_overview() -> None:
    k = compute_kpis(view.latest, view.changes, view.report)
    row1 = st.columns(3)
    row1[0].metric("Products tracked", f"{k.products:,}")
    row1[1].metric("Average price", view.money(k.avg_price))
    row1[2].metric(
        "% available (in stock + low stock)",
        view.pct(k.pct_in_stock),
        help="Share of products the source lists as IN_STOCK or LOW_STOCK.",
    )
    row2 = st.columns(3)
    row2[0].metric("Price changes (latest run)", f"{k.price_changes:,}")
    row2[1].metric(
        "Anomalies (latest run)",
        f"{k.anomalies:,}",
        help="Rows the pipeline flagged as suspicious, e.g. a sudden price jump.",
    )
    row2[2].metric(
        "Last run status",
        STATUS_TEXT.get(k.status, k.status),
        help="Whether the latest scrape passed all quality checks. See Data quality.",
    )
    if view.is_filtered:
        st.caption("KPIs use the current filters; the run status covers the whole run.")

    if k.price_changes == 0 and k.products > 0:
        empty_state(view, "No price changes in the latest run.", key="overview")

    st.subheader("Products tracked per run")
    per_run = products_per_run(view.history)
    if per_run.empty:
        st.info("No run history for the current filters.", icon=":material/info:")
    else:
        st.altair_chart(products_per_run_chart(per_run), width="stretch")
        st.caption(f"{len(per_run)} run(s) so far. Real history grows by one run per day.")


if view.is_fuel:
    fuel_overview()
else:
    books_overview()
