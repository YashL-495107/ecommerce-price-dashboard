"""Data-quality views built from reports/latest.json, history and (when present) run_log.csv."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

from dashboard.contract import EXPECTED_EMPTY_FIELDS

# run_log.csv may name its row count differently; use the first of these that exists.
RUN_LOG_ROW_COLUMNS: tuple[str, ...] = ("rows_clean", "rows", "rows_scraped")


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


def null_rate_frame(report: dict[str, Any]) -> pd.DataFrame:
    """Null rate per field in %, flagging fields the source never publishes."""
    rates = report.get("null_rate") or {}
    df = pd.DataFrame(
        {
            "field": list(rates.keys()),
            "null_pct": [float(v) * 100 for v in rates.values()],
        }
    )
    df["expected_empty"] = df["field"].isin(EXPECTED_EMPTY_FIELDS)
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


@dataclass(frozen=True)
class RunHistory:
    runs: pd.DataFrame  # run_date, status, rows
    source: str  # "run_log" or "history"
    note: str


def run_history(
    report: dict[str, Any], history: pd.DataFrame, run_log: pd.DataFrame | None
) -> RunHistory:
    if run_log is not None and not run_log.empty:
        row_col = next((c for c in RUN_LOG_ROW_COLUMNS if c in run_log.columns), None)
        rows = pd.to_numeric(run_log[row_col], errors="coerce") if row_col else pd.NA
        runs = pd.DataFrame(
            {"run_date": run_log["run_date"], "status": run_log["status"], "rows": rows}
        )
        return RunHistory(runs.reset_index(drop=True), "run_log", "From the pipeline's run log.")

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
    note = (
        "Built from successful runs in history.parquet plus the latest report. "
        "Earlier failed runs aren't recorded until the pipeline publishes a run log."
    )
    return RunHistory(runs, "history", note)
