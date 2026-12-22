"""Fuel prices (sample 1, source A): parsing, contract checks and history discovery.

The fuel history is one immutable parquet file per day under `history_dir`. Raw GitHub URLs
can't list a folder, so the days to load come from `history/index.json` when sample 1
publishes it, otherwise from the PASS rows of the fuel run log (every PASS run writes one
history file). Missing history days become notes, not a fallback: the latest table, changes
and report are still one consistent set.
"""

from __future__ import annotations

import io
import json
import logging
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from typing import Any

import pandas as pd

from dashboard.contract import (
    FUEL_CHANGE_COLUMNS,
    FUEL_HISTORY_COLUMNS,
    FUEL_PRODUCT_COLUMNS,
    FUEL_TEXT_COLUMNS,
    ContractError,
    missing_columns,
    missing_report_keys,
)
from dashboard.fetch import FetchError

logger = logging.getLogger(__name__)

GetBytes = Callable[[str], bytes]
PARALLEL_DOWNLOADS = 8

_TEXT = (
    "product_id", "station_id", "title", "brand", "category", "currency", "unit",
    "stock_status", "address", "postcode", "city", "department_code", "department",
    "region_code", "region", "road_type",
)  # fmt: skip
_UTC = ("shortage_since", "price_updated_at", "scraped_at")


# ---------- parsing ----------


def _read_csv(data: bytes) -> pd.DataFrame:
    text_cols = dict.fromkeys(FUEL_TEXT_COLUMNS, "string")
    return pd.read_csv(io.BytesIO(data), encoding="utf-8-sig", dtype=text_cols)


def _to_date(series: pd.Series) -> pd.Series:
    parsed = pd.to_datetime(series, errors="coerce", utc=True)
    return parsed.dt.tz_localize(None).dt.normalize().astype("datetime64[ns]")


def _to_bool(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series
    return series.astype("string").str.strip().str.lower().isin(["true", "1", "yes"])


def derive_label(df: pd.DataFrame) -> pd.Series:
    """Sample 1's derived label: 'fuel · postcode city · #station_id'.

    The open data identifies stations by id and address only; this label uses published fields.
    Used for history rows of products no longer in latest.csv.
    """
    return (
        df["category"].astype("string") + " · " + df["postcode"].astype("string") + " "
        + df["city"].astype("string") + " · #" + df["station_id"].astype("string")
    )  # fmt: skip


def normalize_latest(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in _TEXT:
        out[col] = out[col].astype("string")
    for col in ("price", "latitude", "longitude"):
        out[col] = pd.to_numeric(out[col], errors="coerce").astype("float64")
    for col in _UTC:
        out[col] = pd.to_datetime(out[col], errors="coerce", utc=True)
    out["run_date"] = _to_date(out["run_date"])
    out["station_closed"] = _to_bool(out["station_closed"])
    out["anomaly_flags"] = out["anomaly_flags"].astype("string").fillna("")
    return out


def normalize_changes(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in ("product_id", "title", "change_type", "old_stock", "new_stock", "category",
                "department_code", "department"):  # fmt: skip
        out[col] = out[col].astype("string")
    for col in ("old_price", "new_price", "pct_change"):
        out[col] = pd.to_numeric(out[col], errors="coerce").astype("float64")
    out["run_date"] = _to_date(out["run_date"])
    out["prev_run_date"] = _to_date(out["prev_run_date"])
    out["is_simulated"] = _to_bool(out["is_simulated"])
    return out


def normalize_history(df: pd.DataFrame, latest: pd.DataFrame) -> pd.DataFrame:
    """Typed history rows, with the label taken from latest.csv (or derived the same way)."""
    out = df.copy()
    for col in ("product_id", "station_id", "category", "department_code", "postcode", "city",
                "stock_status"):  # fmt: skip
        out[col] = out[col].astype("string")
    out["price"] = pd.to_numeric(out["price"], errors="coerce").astype("float64")
    for col in ("shortage_since", "price_updated_at"):
        out[col] = pd.to_datetime(out[col], errors="coerce", utc=True)
    out["run_date"] = _to_date(out["run_date"])
    out["anomaly_flags"] = out["anomaly_flags"].astype("string").fillna("")
    titles = latest.drop_duplicates("product_id").set_index("product_id")["title"]
    out["title"] = out["product_id"].map(titles).astype("string").fillna(derive_label(out))
    return out.sort_values(["run_date", "product_id"]).reset_index(drop=True)


def parse_latest(path: str, data: bytes) -> pd.DataFrame:
    df = _read_csv(data)
    missing = missing_columns(df.columns, FUEL_PRODUCT_COLUMNS)
    if missing:
        raise ContractError(path, missing)
    return normalize_latest(df)


def parse_changes(path: str, data: bytes) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(data), encoding="utf-8-sig", dtype={"department_code": "string"})
    missing = missing_columns(df.columns, FUEL_CHANGE_COLUMNS)
    if missing:
        raise ContractError(path, missing)
    return normalize_changes(df)


def parse_report(path: str, data: bytes) -> dict[str, Any]:
    report = json.loads(data.decode("utf-8-sig"))
    if not isinstance(report, dict):
        raise ContractError(path, ["(report is not a JSON object)"])
    missing = missing_report_keys(report, kind="fuel")
    if missing:
        raise ContractError(path, missing)
    return report


def parse_history_file(path: str, data: bytes) -> pd.DataFrame:
    df = pd.read_parquet(io.BytesIO(data))
    missing = missing_columns(df.columns, FUEL_HISTORY_COLUMNS)
    if missing:
        raise ContractError(path, missing)
    return df


# ---------- history discovery ----------


@dataclass(frozen=True)
class HistoryPlan:
    files: list[tuple[str, str]]  # (run_date, path), oldest first
    source: str  # "manifest", "run_log" or "none"


MANIFEST_VERSION = 1
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ManifestError(ValueError):
    """index.json doesn't match sample 1's manifest spec; the run log is used instead."""


def parse_manifest(data: bytes, history_dir: str) -> list[tuple[str, str]]:
    """Read sample 1's `data/fuel/history/index.json` (format version 1).

    Spec (sample 1 README, fuel output contract):
        {"version": 1, "generated_at": ..., "count": N, "first_date": "YYYY-MM-DD" | null,
         "last_date": ... | null, "total_rows": N,
         "files": [{"date": "YYYY-MM-DD", "file": "<name>.parquet", "rows": N, "bytes": N}, ...]}
    `file` is relative to the history folder; dates are oldest first.

    Returns [(date, path)] oldest first. Raises ManifestError on anything that doesn't match,
    including totals that disagree with the list: a half-written or inconsistent manifest is
    not trusted.
    """
    try:
        obj = json.loads(data.decode("utf-8-sig"))  # spec says no BOM; tolerate one
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ManifestError(f"not valid UTF-8 JSON ({type(exc).__name__})") from exc
    if not isinstance(obj, dict):
        raise ManifestError("not a JSON object")
    version = obj.get("version")
    if version != MANIFEST_VERSION:
        raise ManifestError(f"unsupported version {version!r} (expected {MANIFEST_VERSION})")
    entries = obj.get("files")
    if not isinstance(entries, list):
        raise ManifestError("'files' is missing or not a list")

    out: list[tuple[str, str]] = []
    total_rows = 0
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ManifestError(f"files[{i}] is not an object")
        day, name, rows = entry.get("date"), entry.get("file"), entry.get("rows")
        if not isinstance(day, str) or not _DAY.match(day):
            raise ManifestError(f"files[{i}].date is not YYYY-MM-DD")
        try:
            date.fromisoformat(day)
        except ValueError as exc:
            raise ManifestError(f"files[{i}].date {day!r} is not a real date") from exc
        # A bare file name inside the history folder: no sub-folders, no "..".
        if (
            not isinstance(name, str)
            or not name.endswith(".parquet")
            or "/" in name
            or "\\" in name
            or name.startswith(".")
        ):
            raise ManifestError(f"files[{i}].file is not a .parquet file name")
        if not isinstance(rows, int) or isinstance(rows, bool) or rows < 0:
            raise ManifestError(f"files[{i}].rows is not a whole number")
        total_rows += rows
        out.append((day, f"{history_dir.rstrip('/')}/{name}"))

    days = [d for d, _ in out]
    if len(set(days)) != len(days):
        raise ManifestError("a date is listed twice")
    if days != sorted(days):
        raise ManifestError("files are not sorted oldest first")
    expected = {
        "count": len(out),
        "first_date": days[0] if days else None,
        "last_date": days[-1] if days else None,
        "total_rows": total_rows,
    }
    for key, value in expected.items():
        if obj.get(key) != value:
            raise ManifestError(f"{key} is {obj.get(key)!r} but the file list gives {value!r}")
    return out


def plan_history(
    get: GetBytes,
    history_dir: str,
    manifest_path: str | None,
    run_log: pd.DataFrame | None,
    latest_day: pd.Timestamp | None,
    days: int,
) -> tuple[HistoryPlan, list[str]]:
    """Which daily files to load: the newest `days` up to the latest run date."""
    notes: list[str] = []
    files: list[tuple[str, str]] = []
    source = "none"
    if manifest_path:
        try:
            files = parse_manifest(get(manifest_path), history_dir)
            source = "manifest"
        except (FileNotFoundError, FetchError) as exc:
            if not (isinstance(exc, FileNotFoundError) or exc.status == 404):
                notes.append(f"{manifest_path} could not be downloaded; using the run log")
        except ManifestError as exc:
            logger.warning("invalid manifest %s: %s", manifest_path, exc)
            notes.append(
                f"{manifest_path} doesn't match the expected format ({exc}); "
                "fuel history days come from the run log instead."
            )
        except Exception as exc:  # noqa: BLE001 - a bad manifest must not break the page
            logger.warning("unreadable manifest %s: %s", manifest_path, exc)
            notes.append(
                f"{manifest_path} could not be read; fuel history days come from the run log."
            )
    if source == "none" and run_log is not None and not run_log.empty:
        passed = run_log[run_log["status"] == "PASS"]["run_date"].dropna()
        days_list = sorted({d.strftime("%Y-%m-%d") for d in passed})
        files = [(d, f"{history_dir.rstrip('/')}/{d}.parquet") for d in days_list]
        source = "run_log"
    if latest_day is not None and pd.notna(latest_day):
        cutoff = latest_day.strftime("%Y-%m-%d")
        files = [f for f in files if f[0] <= cutoff]
    return HistoryPlan(files[-days:] if days > 0 else [], source), notes


def load_history(
    plan: HistoryPlan, get: GetBytes, latest: pd.DataFrame
) -> tuple[pd.DataFrame, list[str]]:
    """Download the planned daily files in parallel. Missing days become one note."""
    notes: list[str] = []
    if not plan.files:
        notes.append("No fuel history files found; price movement uses the latest day only.")
        return _latest_as_history(latest), notes

    def fetch(item: tuple[str, str]) -> tuple[str, pd.DataFrame | None, str | None]:
        day, path = item
        try:
            return day, parse_history_file(path, get(path)), None
        except ContractError as exc:
            return day, None, f"missing columns {', '.join(exc.missing)}"
        except FileNotFoundError:
            return day, None, "not in the snapshot"
        except FetchError as exc:
            return day, None, exc.reason
        except Exception as exc:  # noqa: BLE001
            logger.warning("history %s unreadable: %s", path, exc)
            return day, None, type(exc).__name__

    with ThreadPoolExecutor(max_workers=PARALLEL_DOWNLOADS) as pool:
        results = list(pool.map(fetch, plan.files))
    frames = [df for _, df, _ in results if df is not None]
    failed = [(day, why) for day, df, why in results if df is None]
    if failed:
        listed = ", ".join(f"{day} ({why})" for day, why in failed[:5])
        more = f" and {len(failed) - 5} more" if len(failed) > 5 else ""
        notes.append(f"{len(failed)} fuel history day(s) couldn't be loaded: {listed}{more}.")
    if not frames:
        return _latest_as_history(latest), notes
    return normalize_history(pd.concat(frames, ignore_index=True), latest), notes


def _latest_as_history(latest: pd.DataFrame) -> pd.DataFrame:
    cols = [c for c in FUEL_HISTORY_COLUMNS if c in latest.columns] + ["title"]
    return latest[cols].copy().reset_index(drop=True)
