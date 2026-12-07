"""Turn raw bytes into typed DataFrames, and pick live data or the fallback snapshot.

Rule: if any required file of a mode fails (download error or broken contract), the whole
mode is loaded from the bundled snapshot. That way live and snapshot data are never mixed.
"""

from __future__ import annotations

import io
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

import pandas as pd

from dashboard.config import Config
from dashboard.contract import (
    EXPECTED_COLUMNS,
    RUN_LOG_REQUIRED,
    ContractError,
    missing_columns,
    missing_report_keys,
)
from dashboard.fetch import FetchError

logger = logging.getLogger(__name__)

Mode = Literal["books", "simulated"]
Source = Literal["live", "fallback"]
GetBytes = Callable[[str], bytes]

REQUIRED_FILES: tuple[str, ...] = ("latest", "history", "changes", "report")


class DataUnavailableError(Exception):
    """Neither live data nor the fallback snapshot could be loaded."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass
class DataBundle:
    mode: Mode
    source: Source
    latest: pd.DataFrame
    history: pd.DataFrame
    changes: pd.DataFrame
    report: dict[str, Any]
    run_log: pd.DataFrame | None = None
    problems: list[str] = field(default_factory=list)  # why we fell back, contract notes
    notes: list[str] = field(default_factory=list)  # informational, not errors


# ---------- parsing ----------


def read_csv_bytes(data: bytes) -> pd.DataFrame:
    # Sample 1 writes UTF-8 with a BOM; utf-8-sig strips it so the first column name is clean.
    return pd.read_csv(io.BytesIO(data), encoding="utf-8-sig", keep_default_na=True)


def read_parquet_bytes(data: bytes) -> pd.DataFrame:
    return pd.read_parquet(io.BytesIO(data))


def read_json_bytes(data: bytes) -> dict[str, Any]:
    obj = json.loads(data.decode("utf-8-sig"))
    if not isinstance(obj, dict):
        raise ValueError("report is not a JSON object")
    return obj


def _to_bool(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series
    return series.astype("string").str.strip().str.lower().isin(["true", "1", "yes"])


def _to_date(series: pd.Series) -> pd.Series:
    """Dates as tz-naive midnight timestamps (history stores run_date that way)."""
    parsed = pd.to_datetime(series, errors="coerce", utc=True)
    return parsed.dt.tz_localize(None).dt.normalize().astype("datetime64[ns]")


def normalize_products(df: pd.DataFrame) -> pd.DataFrame:
    """Coerce product columns to stable types. Bad values become NaN; nothing is invented."""
    out = df.copy()
    for col in ("product_id", "url", "title", "brand", "category", "currency", "stock_status"):
        out[col] = out[col].astype("string")
    for col in ("price", "original_price", "discount_pct", "rating"):
        out[col] = pd.to_numeric(out[col], errors="coerce").astype("float64")
    for col in ("stock_qty", "review_count"):
        out[col] = pd.to_numeric(out[col], errors="coerce").astype("Int64")
    out["scraped_at"] = pd.to_datetime(out["scraped_at"], errors="coerce", utc=True)
    out["run_date"] = _to_date(out["run_date"])
    out["is_simulated"] = _to_bool(out["is_simulated"])
    out["anomaly_flags"] = out["anomaly_flags"].astype("string").fillna("")
    return out


def normalize_changes(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in ("product_id", "title", "change_type", "old_stock", "new_stock"):
        out[col] = out[col].astype("string")
    for col in ("old_price", "new_price", "pct_change"):
        out[col] = pd.to_numeric(out[col], errors="coerce").astype("float64")
    out["run_date"] = _to_date(out["run_date"])
    out["prev_run_date"] = _to_date(out["prev_run_date"])
    out["is_simulated"] = _to_bool(out["is_simulated"])
    return out


def normalize_run_log(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["run_date"] = _to_date(out["run_date"])
    out["status"] = out["status"].astype("string").str.strip().str.upper()
    return out.sort_values("run_date").reset_index(drop=True)


def parse_file(name: str, path: str, data: bytes) -> pd.DataFrame | dict[str, Any]:
    """Parse and validate one required file. Raises ContractError if columns/keys are missing."""
    if name == "report":
        report = read_json_bytes(data)
        missing = missing_report_keys(report)
        if missing:
            raise ContractError(path, missing)
        return report
    df = read_parquet_bytes(data) if path.endswith(".parquet") else read_csv_bytes(data)
    missing = missing_columns(df.columns, EXPECTED_COLUMNS[name])
    if missing:
        raise ContractError(path, missing)
    return normalize_changes(df) if name == "changes" else normalize_products(df)


# ---------- loading ----------


def _load_required(
    paths: dict[str, str], get_bytes: GetBytes
) -> tuple[dict[str, Any] | None, list[str]]:
    """Load every required file with one getter. Returns (parsed, problems)."""
    parsed: dict[str, Any] = {}
    problems: list[str] = []
    for name in REQUIRED_FILES:
        path = paths[name]
        try:
            parsed[name] = parse_file(name, path, get_bytes(path))
        except ContractError as exc:
            missing = ", ".join(exc.missing)
            problems.append(f"{path} does not match the data contract. Missing: {missing}")
        except FetchError as exc:
            problems.append(f"{path} could not be downloaded ({exc.reason})")
        except FileNotFoundError:
            problems.append(f"{path} is not in the bundled snapshot")
        except Exception as exc:  # noqa: BLE001 - any parse error must not crash the app
            logger.exception("failed to parse %s", path)
            problems.append(f"{path} could not be read ({type(exc).__name__}: {exc})")
    return (parsed if not problems else None), problems


def _load_run_log(path: str | None, get_bytes: GetBytes) -> tuple[pd.DataFrame | None, str | None]:
    """Optional file. Absent (404, or not in the snapshot) just means "no run log"."""
    if not path:
        return None, None
    try:
        df = read_csv_bytes(get_bytes(path))
    except FileNotFoundError:
        return None, None
    except FetchError as exc:
        if exc.status == 404:
            return None, None
        return None, f"{path} could not be downloaded ({exc.reason}); run history uses history"
    except Exception as exc:  # noqa: BLE001
        logger.warning("run log unreadable: %s", exc)
        return None, f"{path} could not be read; run history uses history instead"
    missing = missing_columns(df.columns, RUN_LOG_REQUIRED)
    if missing:
        return None, f"{path} is missing {', '.join(missing)}; run history uses history instead"
    return normalize_run_log(df), None


def load_bundle(mode: Mode, cfg: Config, live_get: GetBytes, fallback_get: GetBytes) -> DataBundle:
    paths = cfg.files[mode]
    parsed, problems = _load_required(paths, live_get)
    source: Source = "live"
    if parsed is None:
        logger.warning("live %s data unavailable, using fallback: %s", mode, problems)
        parsed, fallback_problems = _load_required(paths, fallback_get)
        source = "fallback"
        if parsed is None:
            raise DataUnavailableError(problems + fallback_problems)

    # The run log comes from the same place as the other files, so the run history always
    # matches the data on screen (live with live, snapshot with snapshot).
    notes: list[str] = []
    run_log_get = live_get if source == "live" else fallback_get
    run_log, note = _load_run_log(paths.get("run_log"), run_log_get)
    if note:
        notes.append(note)

    bundle = DataBundle(
        mode=mode,
        source=source,
        latest=parsed["latest"],
        history=parsed["history"],
        changes=parsed["changes"],
        report=parsed["report"],
        run_log=run_log,
        problems=problems,
        notes=notes,
    )
    if mode == "books":
        flagged = int(bundle.latest["is_simulated"].sum())
        if flagged:
            notes.append(f"{flagged} rows in the real feed are marked is_simulated=true")
    return bundle
