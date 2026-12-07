"""Sample 1's output contract: which columns/keys each file must have."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

PRODUCT_COLUMNS: tuple[str, ...] = (
    "product_id", "url", "title", "brand", "category", "price", "currency",
    "original_price", "discount_pct", "stock_status", "stock_qty", "rating",
    "review_count", "scraped_at", "run_date", "is_simulated", "anomaly_flags",
)  # fmt: skip

CHANGE_COLUMNS: tuple[str, ...] = (
    "run_date", "prev_run_date", "product_id", "title", "change_type", "old_price",
    "new_price", "pct_change", "old_stock", "new_stock", "is_simulated",
)  # fmt: skip

REPORT_KEYS: tuple[str, ...] = (
    "status", "run_date", "rows_scraped", "rows_clean", "rows_dropped",
    "dropped_by_reason", "duplicates_removed", "null_rate", "anomalies_found",
    "anomalies_by_flag", "changes_by_type", "prev_run_date", "checks",
)  # fmt: skip

# ---------- fuel (sample 1, source A: French open data) ----------

FUEL_PRODUCT_COLUMNS: tuple[str, ...] = (
    "product_id", "station_id", "title", "brand", "category", "price", "currency", "unit",
    "stock_status", "shortage_since", "price_updated_at", "address", "postcode", "city",
    "department_code", "department", "region_code", "region", "latitude", "longitude",
    "road_type", "station_closed", "scraped_at", "run_date", "anomaly_flags",
)  # fmt: skip

FUEL_CHANGE_COLUMNS: tuple[str, ...] = CHANGE_COLUMNS + (
    "category",
    "department_code",
    "department",
)

# Daily history files keep only these columns (join on product_id/station_id for the rest).
FUEL_HISTORY_COLUMNS: tuple[str, ...] = (
    "run_date", "product_id", "station_id", "category", "department_code", "postcode", "city",
    "price", "stock_status", "shortage_since", "price_updated_at", "anomaly_flags",
)  # fmt: skip

# The fuel report carries attribution; the licence requires showing it, so it's mandatory.
FUEL_REPORT_KEYS: tuple[str, ...] = REPORT_KEYS + ("source",)
FUEL_SOURCE_KEYS: tuple[str, ...] = ("name", "page", "licence", "licence_url", "last_modified")

# Codes with leading zeros (e.g. department "01") must be read as text, never as numbers.
FUEL_TEXT_COLUMNS: tuple[str, ...] = (
    "product_id", "station_id", "postcode", "department_code", "region_code",
)  # fmt: skip

# run_log.csv is optional; only these two columns are required to draw run history.
RUN_LOG_REQUIRED: tuple[str, ...] = ("run_date", "status")

RUN_STATUSES: tuple[str, ...] = ("PASS", "SKIPPED", "FAIL")  # SKIPPED: fuel file not published yet

STOCK_STATUSES: tuple[str, ...] = ("IN_STOCK", "LOW_STOCK", "OUT_OF_STOCK", "UNKNOWN")
CHANGE_TYPES: tuple[str, ...] = ("PRICE_CHANGE", "OUT_OF_STOCK", "BACK_IN_STOCK", "NEW", "REMOVED")

# Fields the source site never publishes, so they are empty in real data by design.
EXPECTED_EMPTY_FIELDS: tuple[str, ...] = ("brand", "original_price", "discount_pct")

EXPECTED_COLUMNS: dict[str, tuple[str, ...]] = {
    "latest": PRODUCT_COLUMNS,
    "history": PRODUCT_COLUMNS,
    "changes": CHANGE_COLUMNS,
}


def missing_columns(present: Iterable[str], expected: Iterable[str]) -> list[str]:
    """Expected names that are absent, in contract order."""
    have = set(present)
    return [name for name in expected if name not in have]


def missing_report_keys(report: dict[str, Any], kind: str = "books") -> list[str]:
    if kind != "fuel":
        return missing_columns(report.keys(), REPORT_KEYS)
    missing = missing_columns(report.keys(), FUEL_REPORT_KEYS)
    source = report.get("source")
    if isinstance(source, dict):
        missing += [f"source.{k}" for k in missing_columns(source.keys(), FUEL_SOURCE_KEYS)]
    elif "source" not in missing:
        missing.append("source")
    return missing


class ContractError(Exception):
    """A file loaded but does not match the contract."""

    def __init__(self, path: str, missing: list[str]) -> None:
        super().__init__(f"{path} is missing: {', '.join(missing)}")
        self.path = path
        self.missing = missing
