"""Overview: headline KPIs and how many products each run tracked."""

import streamlit as st

from dashboard.charts import products_per_run_chart
from dashboard.formatting import fmt_money, fmt_pct
from dashboard.transforms import compute_kpis, products_per_run
from dashboard.ui import current_view, empty_state, filter_caption

view = current_view()
st.title("Overview")
filter_caption(view)

k = compute_kpis(view.latest, view.changes, view.report)
row1 = st.columns(3)
row1[0].metric("Products tracked", f"{k.products:,}")
row1[1].metric("Average price", fmt_money(k.avg_price))
row1[2].metric(
    "% available (in stock + low stock)",
    fmt_pct(k.pct_in_stock),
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
    {"PASS": "✅ PASS", "FAIL": "❌ FAIL"}.get(k.status, k.status),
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
    st.altair_chart(products_per_run_chart(per_run), use_container_width=True)
    st.caption(f"{len(per_run)} run(s) so far. Real history grows by one run per day.")
