"""Data quality: the latest pipeline report and the run history. Proof the numbers hold up."""

import pandas as pd
import streamlit as st

from dashboard import quality
from dashboard.charts import null_rate_chart, run_history_chart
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
badge_color = {"PASS": "green", "SKIPPED": "orange", "FAIL": "red"}.get(summary.status, "gray")
badge_icon = {
    "PASS": ":material/check_circle:",
    "SKIPPED": ":material/schedule:",
    "FAIL": ":material/cancel:",
}.get(summary.status, ":material/help:")
st.badge(f"Status: {summary.status}", color=badge_color, icon=badge_icon)
date_label = "Official file for" if view.is_fuel else "Run date"
st.caption(
    f"{date_label} {summary.run_date}{'' if view.is_fuel else ' (UTC)'} · "
    f"{summary.checks_passed} of {summary.checks_total} checks passed"
)
if summary.status == "FAIL":
    st.error(
        "The latest run failed its checks, so its data was not published. "
        "The other pages show the last run that passed.",
        icon=":material/error:",
    )
if summary.status == "SKIPPED":
    st.warning(
        "The latest run was skipped: the official file for that day wasn't usable yet. "
        "Nothing was published for it, and the pipeline retries it the next morning. "
        "The other pages show the newest day that passed.",
        icon=":material/schedule:",
    )

in_scope = int(report.get("rows_in_scope") or 0) if view.is_fuel else summary.rows_clean
if view.is_fallback and len(view.bundle.latest) < in_scope:
    what = (
        f"the {in_scope:,} rows of the 5 departments shown"
        if view.is_fuel
        else f"the full {summary.rows_scraped:,}-row run"
    )
    st.info(
        f"This report describes {what}, not the {len(view.bundle.latest):,}-row snapshot shown "
        "on the other pages.",
        icon=":material/info:",
    )

cols = st.columns(5)
if view.is_fuel:
    departments = report.get("departments") or []
    cols[0].metric(
        "Rows in the file (all France)",
        f"{summary.rows_scraped:,}",
        help="The quality checks run on the whole national file.",
    )
    cols[1].metric(
        f"Rows kept ({len(departments)} departments)",
        f"{in_scope:,}",
        help="Departments published by the pipeline: " + ", ".join(map(str, departments)),
    )
    cols[2].metric("Rows dropped", f"{summary.rows_dropped:,}")
    cols[3].metric("Duplicates removed", f"{summary.duplicates_removed:,}")
    cols[4].metric("Anomalies flagged", f"{summary.anomalies_found:,}")
    share = report.get("stale_price_share")
    if share is not None:
        stale_days = report.get("stale_price_days", 7)
        st.metric(
            f"Prices not updated for more than {stale_days} days",
            view.pct(float(share) * 100),
            help="Information only; the pipeline never fails on it. About 20% is normal "
            "for this source: many stations change prices rarely.",
        )
else:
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
            width="stretch",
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
            width="stretch",
            column_config={"flag": "Flag", "count": "Products"},
        )
        detail = report.get("anomalies")  # optional extra field: list of flagged products
        if isinstance(detail, list) and detail:
            with st.expander("Flagged products"):
                st.dataframe(pd.DataFrame(detail), hide_index=True, width="stretch")

st.markdown("**Empty values per field**")
null_rates = quality.null_rate_frame(report, view.kind)
if null_rates.empty:
    st.info("The report has no per-field null rates.", icon=":material/info:")
elif view.is_fuel:
    st.altair_chart(
        null_rate_chart(null_rates, "Should be filled", "Empty for a known reason"),
        width="stretch",
    )
    reasons = null_rates[null_rates["expected_empty"]]
    st.caption(
        "Rates cover the whole national file. Known reasons: "
        + "; ".join(f"`{r.field}` {r.reason}" for r in reasons.itertuples())
        + "."
    )
    # The rates are national; check the rows actually shown before raising a warning.
    shown = view.bundle.latest
    complete_here: list[str] = []
    for row in quality.unexpected_nulls(null_rates).itertuples():
        gaps_here = int(shown[row.field].isna().sum()) if row.field in shown.columns else None
        if gaps_here == 0:
            complete_here.append(f"`{row.field}` ({view.pct(row.null_pct)})")
            continue
        st.warning(
            f"`{row.field}` is empty on {view.pct(row.null_pct)} of rows in the national file"
            + (f" and on {gaps_here:,} rows shown here" if gaps_here else "")
            + ". This field should normally be filled.",
            icon=":material/warning:",
        )
    if complete_here:
        st.caption(
            "Small gaps in the national file only: "
            + ", ".join(complete_here)
            + ". Every row in the departments shown here has these fields."
        )
else:
    st.altair_chart(null_rate_chart(null_rates), width="stretch")
    st.caption(
        "Empty brand/original price fields are expected: the source site doesn't publish them."
    )
    surprises = quality.unexpected_nulls(null_rates)
    for row in surprises.itertuples():
        st.warning(
            f"`{row.field}` is empty on {view.pct(row.null_pct)} of rows. "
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
        width="stretch",
        column_config={"check": "Check", "result": "Result", "message": "Details"},
    )

# ---------- run history ----------
st.subheader("Run history")
history = quality.run_history(
    report, view.bundle.history, view.bundle.run_log, mode=view.mode, kind=view.kind
)
st.caption(history.note)
runs = history.runs
if runs.empty:
    st.info("No runs recorded yet.", icon=":material/info:")
else:
    passed = int((runs["status"] == "PASS").sum())
    skipped = int((runs["status"] == "SKIPPED").sum())
    resolved = int(runs["resolved"].sum()) if "resolved" in runs.columns else 0
    st.caption(
        f"{passed} of {len(runs)} recorded runs passed"
        + (f", {skipped} skipped" if skipped else "")
        + (
            f"; {resolved} of the days that didn't pass were re-processed and passed later"
            if resolved
            else ""
        )
        + "."
    )
    if view.is_fuel:
        chart = run_history_chart(runs, "Rows (all France)", "Day the official file covers")
    else:
        chart = run_history_chart(runs)
    st.altair_chart(chart, width="stretch")
    table = runs.drop(
        columns=[c for c in ("run_label", "attempt", "resolved") if c in runs.columns]
    ).iloc[::-1]  # newest first, keeping log order within a date
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={
            "run_date": date_column("File date" if view.is_fuel else "Run date"),
            "status": "Status",
            "rows": st.column_config.NumberColumn(
                "Clean rows (all France)" if view.is_fuel else "Clean rows", format="%d"
            ),
            "started_at": "Started (UTC)",
            "rows_scraped": st.column_config.NumberColumn("Scraped", format="%d"),
            "rows_dropped": st.column_config.NumberColumn("Dropped", format="%d"),
            "duplicates_removed": st.column_config.NumberColumn("Duplicates", format="%d"),
            "anomalies_found": st.column_config.NumberColumn("Anomalies", format="%d"),
            "failed_checks": "Failed checks",
            "duration_seconds": st.column_config.NumberColumn("Duration (s)", format="%.0f"),
            "error_message": st.column_config.TextColumn(
                "Message (failed / skipped runs)" if view.is_fuel else "Error (failed runs)",
                width="large",
            ),
            "resolved_on": st.column_config.TextColumn(
                "Later passed on",
                help="For a skipped or failed day: when a retry of the same date passed.",
            ),
        },
    )
    # One callout per day that didn't pass, in log order. A day retried and passed later is
    # shown as resolved; the original message stays available but isn't the current state.
    is_resolved = runs["resolved"] if "resolved" in runs.columns else False
    for run in runs[runs["status"].isin(["SKIPPED", "FAIL"]) & is_resolved].itertuples():
        st.success(f"**{quality.resolved_text(run)}**", icon=":material/check_circle:")
        with st.expander(f"Original message ({run.run_date:%Y-%m-%d}, {run.status})"):
            message = str(getattr(run, "error_message", "") or "").strip()
            checks_failed = str(getattr(run, "failed_checks", "") or "").strip()
            started = str(getattr(run, "started_at", "") or "").strip()
            if started:
                st.markdown(f"Run started {started}.")
            if checks_failed:
                st.markdown(f"Failed checks: `{checks_failed}`")
            st.text(message or "No message recorded.")
    unresolved = runs[~is_resolved] if "resolved" in runs.columns else runs
    failed = unresolved[unresolved["status"] == "FAIL"]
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
    for run in unresolved[unresolved["status"] == "SKIPPED"].itertuples():
        message = str(getattr(run, "error_message", "") or "").strip()
        checks_failed = str(getattr(run, "failed_checks", "") or "").strip()
        detail = message or (f"Check: {checks_failed}." if checks_failed else "")
        st.warning(
            f"**Skipped day {run.run_label}.** {detail} The official file wasn't usable yet, "
            "so nothing was published for that day; the pipeline retries recent missing days.",
            icon=":material/schedule:",
        )
