"""Data-quality views built from reports/latest.json, history and (when present) run_log.csv."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

from dashboard.contract import EXPECTED_EMPTY_FIELDS

# Fields that are empty for a known reason, per data kind (reason shown on the page).
EXPECTED_EMPTY: dict[str, dict[str, str]] = {
    "books": {f: "not published by the source site" for f in EXPECTED_EMPTY_FIELDS},
    "fuel": {
        "brand": "not published in the open data",
        "price": "empty on out-of-stock rows",
        "price_updated_at": "empty on out-of-stock rows",
        "shortage_since": "only set while a fuel is out of stock",
    },
}

# run_log.csv (sample 1, 18 columns). Only run_date + status are required; the rest are
# shown when present. Change-count columns (PRICE_CHANGE, ...) are deliberately NOT used: on
# FAIL rows they describe a rejected run, not real price/stock events.
RUN_LOG_ROW_COLUMNS: tuple[str, ...] = ("rows_clean", "rows", "rows_scraped")
RUN_LOG_DISPLAY_COLUMNS: tuple[str, ...] = (
    "started_at", "rows_scraped", "rows_dropped", "duplicates_removed", "anomalies_found",
    "failed_checks", "duration_seconds", "error_message",
)  # fmt: skip


@dataclass(frozen=True)
class QualitySummary:
    status: str
    run_date: str
    rows_scraped: int
    rows_clean: int
    rows_dropped: int
    duplicates_removed: int
    anomalies_found: int
    checks_passed: int
    checks_total: int


def _int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def quality_summary(report: dict[str, Any]) -> QualitySummary:
    checks = report.get("checks") or []
    return QualitySummary(
        status=str(report.get("status", "UNKNOWN")).upper(),
        run_date=str(report.get("run_date", "")),
        rows_scraped=_int(report.get("rows_scraped")),
        rows_clean=_int(report.get("rows_clean")),
        rows_dropped=_int(report.get("rows_dropped")),
        duplicates_removed=_int(report.get("duplicates_removed")),
        anomalies_found=_int(report.get("anomalies_found")),
        checks_passed=sum(1 for c in checks if c.get("passed")),
        checks_total=len(checks),
    )


def counts_frame(counts: dict[str, Any] | None, label: str) -> pd.DataFrame:
    """{"reason": n, ...} -> DataFrame[label, count], biggest first."""
    items = [(str(k), _int(v)) for k, v in (counts or {}).items()]
    df = pd.DataFrame(items, columns=[label, "count"])
    return df.sort_values(["count", label], ascending=[False, True]).reset_index(drop=True)


def null_rate_frame(report: dict[str, Any], kind: str = "books") -> pd.DataFrame:
    """Null rate per field in %, flagging fields that are empty for a known reason."""
    rates = report.get("null_rate") or {}
    df = pd.DataFrame(
        {
            "field": list(rates.keys()),
            "null_pct": [float(v) * 100 for v in rates.values()],
        }
    )
    reasons = EXPECTED_EMPTY.get(kind, {})
    df["expected_empty"] = df["field"].isin(list(reasons))
    df["reason"] = df["field"].map(reasons).fillna("")
    return df


def unexpected_nulls(null_rates: pd.DataFrame) -> pd.DataFrame:
    """Fields with gaps that are NOT explained by the source site: worth a look."""
    return null_rates[(~null_rates["expected_empty"]) & (null_rates["null_pct"] > 0)]


def checks_table(report: dict[str, Any]) -> pd.DataFrame:
    rows = [
        {
            "check": str(c.get("name", "")),
            "result": "PASS" if c.get("passed") else "FAIL",
            "message": str(c.get("message", "")),
        }
        for c in (report.get("checks") or [])
    ]
    return pd.DataFrame(rows, columns=["check", "result", "message"])


NOT_PASSED: tuple[str, ...] = ("SKIPPED", "FAIL")


def mark_resolved(runs: pd.DataFrame) -> pd.DataFrame:
    """For each SKIPPED / FAIL row, note whether a later row for the same date passed.

    The run log is append-only: a retried day keeps its first SKIPPED or FAIL row and gains a
    PASS row below it. Adds (nothing is removed or rewritten):
    - `attempt`: 1 for the first row of a date, 2 for the next, ...
    - `resolved`: True when a later row for the same date is a PASS;
    - `resolved_on`: the UTC day that PASS run started ("" if not given or not resolved).
    `runs` must be in log order (oldest first), as `_from_run_log` returns it.
    """
    out = runs.reset_index(drop=True).copy()
    out["attempt"] = out.groupby("run_date").cumcount() + 1
    out["resolved"] = False
    out["resolved_on"] = ""
    started = (
        pd.to_datetime(out["started_at"], errors="coerce", utc=True)
        if "started_at" in out.columns
        else pd.Series(pd.NaT, index=out.index)
    )
    for i in out.index[out["status"].isin(NOT_PASSED)]:
        later = out.index[
            (out.index > i) & (out["run_date"] == out.at[i, "run_date"]) & (out["status"] == "PASS")
        ]
        if len(later):
            out.at[i, "resolved"] = True
            day = started[later[0]]
            out.at[i, "resolved_on"] = "" if pd.isna(day) else day.strftime("%Y-%m-%d")
    return out


def resolved_text(run: Any) -> str:
    """'2026-12-20: skipped on first try (source_fresh), re-processed and passed on 2026-12-22.'"""
    verb = "skipped" if run.status == "SKIPPED" else "failed"
    attempt = "first try" if run.attempt == 1 else f"try {run.attempt}"
    checks = str(getattr(run, "failed_checks", "") or "").strip()
    reason = f" ({checks})" if checks else ""
    when = f"on {run.resolved_on}" if run.resolved_on else "later"
    return f"{run.run_date:%Y-%m-%d}: {verb} on {attempt}{reason}, re-processed and passed {when}."


@dataclass(frozen=True)
class RunHistory:
    runs: pd.DataFrame  # run_date, run_label, status, rows, [+ run-log detail columns]
    source: str  # "run_log" or "history"
    note: str


def _label_runs(runs: pd.DataFrame, by_date: bool = False) -> pd.DataFrame:
    """A unique x-axis label per run: the start time when known (several runs a day are
    possible), otherwise the run date. Fuel runs are labelled by the day the file covers,
    because a back-fill processes many days in one session."""
    dates = runs["run_date"].dt.strftime("%Y-%m-%d")
    if "started_at" in runs.columns and not by_date:
        started = pd.to_datetime(runs["started_at"], errors="coerce", utc=True)
        label = started.dt.strftime("%Y-%m-%d %H:%M").fillna(dates)
    else:
        label = dates
    runs = runs.assign(run_label=label)
    dupes = runs["run_label"].duplicated(keep=False)
    if dupes.any():  # still ambiguous: number them
        n = runs.groupby("run_label").cumcount() + 1
        runs.loc[dupes, "run_label"] = runs.loc[dupes, "run_label"] + " #" + n[dupes].astype(str)
    return runs


def _from_run_log(run_log: pd.DataFrame) -> pd.DataFrame:
    row_col = next((c for c in RUN_LOG_ROW_COLUMNS if c in run_log.columns), None)
    runs = pd.DataFrame(
        {
            "run_date": run_log["run_date"],
            "status": run_log["status"],
            "rows": pd.to_numeric(run_log[row_col], errors="coerce") if row_col else pd.NA,
        }
    )
    for col in RUN_LOG_DISPLAY_COLUMNS:
        if col in run_log.columns:
            runs[col] = run_log[col]
    if "failed_checks" in runs.columns:
        runs["failed_checks"] = runs["failed_checks"].astype("string").fillna("")
    if "error_message" in runs.columns:
        # Messages only make sense on FAIL / SKIPPED rows; keep PASS rows clean.
        msg = runs["error_message"].astype("string").fillna("")
        runs["error_message"] = msg.where(runs["status"].isin(["FAIL", "SKIPPED"]), "")
    sort_cols = ["run_date", "started_at"] if "started_at" in runs.columns else ["run_date"]
    return runs.sort_values(sort_cols, kind="stable").reset_index(drop=True)


def run_history(
    report: dict[str, Any],
    history: pd.DataFrame,
    run_log: pd.DataFrame | None,
    mode: str = "books",
    kind: str = "books",
) -> RunHistory:
    if run_log is not None and not run_log.empty:
        runs = _label_runs(mark_resolved(_from_run_log(run_log)), by_date=kind == "fuel")
        if kind == "fuel":
            note = (
                "From the fuel pipeline's run log: one row per daily file, including skipped "
                "and failed days. Dates are the day each official file covers."
            )
        elif mode == "simulated":
            note = "From the simulated run log (every run, including the simulated failure)."
        else:
            note = "From the pipeline's run log (every run, including failures)."
        return RunHistory(runs, "run_log", note)

    # No run log yet: history.parquet holds only successful runs, so each run_date in it is
    # a PASS. The only FAIL we can know about is the latest report's.
    per_run = history.groupby("run_date").size().reset_index(name="rows")
    per_run["status"] = "PASS"
    status = str(report.get("status", "")).upper()
    report_date = pd.to_datetime(report.get("run_date"), errors="coerce")
    if status == "FAIL" and pd.notna(report_date) and report_date not in set(per_run["run_date"]):
        fail = pd.DataFrame(
            {
                "run_date": [report_date],
                "rows": [_int(report.get("rows_clean"))],
                "status": [status],
            }
        )
        per_run = pd.concat([per_run, fail], ignore_index=True)
    runs = per_run.sort_values("run_date")[["run_date", "status", "rows"]].reset_index(drop=True)
    if kind == "fuel":
        note = "No fuel run log available: one bar per daily history file (successful runs only)."
    elif mode == "simulated":
        note = "One bar per day in the simulated history."
    else:
        note = (
            "Built from successful runs in history.parquet plus the latest report, "
            "so earlier failed runs aren't shown."
        )
    return RunHistory(_label_runs(runs), "history", note)
