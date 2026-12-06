"""Data quality: the latest pipeline report and the run history. Proof the numbers hold up."""

import pandas as pd
import streamlit as st

from dashboard import quality
from dashboard.charts import null_rate_chart, run_history_chart
from dashboard.formatting import fmt_pct
from dashboard.ui import current_view, date_column

view = current_view()
report = view.report
summary = quality.quality_summary(report)

st.title("Data quality")
st.caption(
    "Every scrape is validated before its data is published. This page shows the checks "
    "behind the numbers on the other pages."
)

# ---------- latest report ----------
st.subheader("Latest run")
badge_color = {"PASS": "green", "FAIL": "red"}.get(summary.status, "gray")
badge_icon = {"PASS": ":material/check_circle:", "FAIL": ":material/cancel:"}.get(
    summary.status, ":material/help:"
)
st.badge(f"Status: {summary.status}", color=badge_color, icon=badge_icon)
st.caption(
    f"Run date {summary.run_date} (UTC) · "
    f"{summary.checks_passed} of {summary.checks_total} checks passed"
)
if summary.status == "FAIL":
    st.error(
        "The latest run failed its checks, so its data was not published. "
        "The other pages show the last run that passed.",
        icon=":material/error:",
    )
if view.is_fallback and len(view.bundle.latest) < summary.rows_clean:
    st.info(
        f"This report describes the full {summary.rows_scraped:,}-row run, not the "
        f"{len(view.bundle.latest):,}-row snapshot shown on the other pages.",
        icon=":material/info:",
    )

cols = st.columns(5)
cols[0].metric("Rows scraped", f"{summary.rows_scraped:,}")
cols[1].metric("Rows clean", f"{summary.rows_clean:,}")
cols[2].metric("Rows dropped", f"{summary.rows_dropped:,}")
cols[3].metric("Duplicates removed", f"{summary.duplicates_removed:,}")
cols[4].metric("Anomalies flagged", f"{summary.anomalies_found:,}")

left, right = st.columns(2)
with left:
    st.markdown("**Why rows were dropped**")
    dropped = quality.counts_frame(report.get("dropped_by_reason"), "reason")
    if dropped.empty:
        st.success("No rows dropped in this run.", icon=":material/check:")
    else:
        st.dataframe(
            dropped,
            hide_index=True,
            use_container_width=True,
            column_config={"reason": "Reason", "count": "Rows"},
        )
with right:
    st.markdown("**Anomalies by flag**")
    flags = quality.counts_frame(report.get("anomalies_by_flag"), "flag")
    if flags.empty:
        st.success("No anomalies flagged in this run.", icon=":material/check:")
    else:
        st.dataframe(
            flags,
            hide_index=True,
            use_container_width=True,
            column_config={"flag": "Flag", "count": "Products"},
        )
        detail = report.get("anomalies")  # optional extra field: list of flagged products
        if isinstance(detail, list) and detail:
            with st.expander("Flagged products"):
                st.dataframe(pd.DataFrame(detail), hide_index=True, use_container_width=True)

st.markdown("**Empty values per field**")
null_rates = quality.null_rate_frame(report)
if null_rates.empty:
    st.info("The report has no per-field null rates.", icon=":material/info:")
else:
    st.altair_chart(null_rate_chart(null_rates), use_container_width=True)
    st.caption(
        "Empty brand/original price fields are expected: the source site doesn't publish them."
    )
    surprises = quality.unexpected_nulls(null_rates)
    for row in surprises.itertuples():
        st.warning(
            f"`{row.field}` is empty on {fmt_pct(row.null_pct)} of rows. "
            "This field should normally be filled.",
            icon=":material/warning:",
        )

st.markdown("**Checks**")
checks = quality.checks_table(report)
if checks.empty:
    st.info("The report lists no checks.", icon=":material/info:")
else:
    st.dataframe(
        checks,
        hide_index=True,
        use_container_width=True,
        column_config={"check": "Check", "result": "Result", "message": "Details"},
    )

# ---------- run history ----------
st.subheader("Run history")
history = quality.run_history(report, view.bundle.history, view.bundle.run_log, mode=view.mode)
st.caption(history.note)
runs = history.runs
if runs.empty:
    st.info("No runs recorded yet.", icon=":material/info:")
else:
    passed = int((runs["status"] == "PASS").sum())
    st.caption(f"{passed} of {len(runs)} recorded runs passed.")
    st.altair_chart(run_history_chart(runs), use_container_width=True)
    table = runs.drop(columns=["run_label"]).sort_values("run_date", ascending=False)
    st.dataframe(
        table,
        hide_index=True,
        use_container_width=True,
        column_config={
            "run_date": date_column("Run date"),
            "status": "Status",
            "rows": st.column_config.NumberColumn("Clean rows", format="%d"),
            "started_at": "Started (UTC)",
            "rows_scraped": st.column_config.NumberColumn("Scraped", format="%d"),
            "rows_dropped": st.column_config.NumberColumn("Dropped", format="%d"),
            "duplicates_removed": st.column_config.NumberColumn("Duplicates", format="%d"),
            "anomalies_found": st.column_config.NumberColumn("Anomalies", format="%d"),
            "failed_checks": "Failed checks",
            "duration_seconds": st.column_config.NumberColumn("Duration (s)", format="%.0f"),
            "error_message": st.column_config.TextColumn("Error (failed runs)", width="large"),
        },
    )
    failed = runs[runs["status"] == "FAIL"]
    for run in failed.itertuples():
        message = str(getattr(run, "error_message", "") or "").strip()
        checks_failed = str(getattr(run, "failed_checks", "") or "").strip()
        detail = message or (f"Failed checks: {checks_failed}" if checks_failed else "No details")
        detail = detail if detail.endswith((".", "!", "?")) else detail + "."
        st.error(
            f"**Failed run {run.run_label}.** {detail} Its data was not published; "
            "the next run was compared with the last good one.",
            icon=":material/cancel:",
        )
