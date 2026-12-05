"""Small, hand-made fixtures that follow sample 1's contract."""

from __future__ import annotations

import io
import json
from typing import Any

import pandas as pd
import pytest

from dashboard.config import load_config
from dashboard.contract import CHANGE_COLUMNS, PRODUCT_COLUMNS


def product_row(pid: str, run_date: str, price: float, **kw: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "product_id": pid,
        "url": f"https://books.toscrape.com/{pid}",
        "title": kw.get("title", f"Book {pid}"),
        "brand": None,
        "category": kw.get("category", "Poetry"),
        "price": price,
        "currency": "GBP",
        "original_price": None,
        "discount_pct": None,
        "stock_status": kw.get("stock_status", "IN_STOCK"),
        "stock_qty": kw.get("stock_qty", 10),
        "rating": kw.get("rating", 3),
        "review_count": 0,
        "scraped_at": f"{run_date}T06:20:00Z",
        "run_date": run_date,
        "is_simulated": kw.get("is_simulated", False),
        "anomaly_flags": kw.get("anomaly_flags", ""),
    }
    return row


def make_history() -> pd.DataFrame:
    """3 products over 3 days. A: 10 -> 12 -> 9; B: 20 flat, goes OOS on day 3; C: new on day 2."""
    rows = [
        product_row("A", "2026-12-01", 10.0, category="Poetry"),
        product_row("B", "2026-12-01", 20.0, category="Default", rating=5),
        product_row("A", "2026-12-02", 12.0, category="Poetry"),
        product_row("B", "2026-12-02", 20.0, category="Default", rating=5),
        product_row("C", "2026-12-02", 30.0, category="Travel", stock_status="LOW_STOCK",
                    stock_qty=2, anomaly_flags="price_jump"),
        product_row("A", "2026-12-03", 9.0, category="Poetry"),
        product_row("B", "2026-12-03", 20.0, category="Default", rating=5,
                    stock_status="OUT_OF_STOCK", stock_qty=0),
        product_row("C", "2026-12-03", 30.0, category="Travel", stock_status="LOW_STOCK",
                    stock_qty=2, anomaly_flags="price_jump;low_rating"),
    ]  # fmt: skip
    return pd.DataFrame(rows, columns=list(PRODUCT_COLUMNS))


def make_changes() -> pd.DataFrame:
    rows = [
        ["2026-12-03", "2026-12-02", "A", "Book A", "PRICE_CHANGE", 12.0, 9.0, -25.0,
         "IN_STOCK", "IN_STOCK", False],
        ["2026-12-03", "2026-12-02", "B", "Book B", "OUT_OF_STOCK", 20.0, 20.0, 0.0,
         "IN_STOCK", "OUT_OF_STOCK", False],
    ]  # fmt: skip
    return pd.DataFrame(rows, columns=list(CHANGE_COLUMNS))


def make_report(status: str = "PASS") -> dict[str, Any]:
    return {
        "status": status,
        "run_date": "2026-12-03",
        "rows_scraped": 4,
        "rows_clean": 3,
        "rows_dropped": 1,
        "dropped_by_reason": {"missing_price": 1},
        "duplicates_removed": 0,
        "null_rate": {"title": 0.0, "brand": 1.0, "original_price": 1.0, "price": 0.0},
        "anomalies_found": 1,
        "anomalies_by_flag": {"price_jump": 1},
        "changes_by_type": {"PRICE_CHANGE": 1, "OUT_OF_STOCK": 1},
        "prev_run_date": "2026-12-02",
        "checks": [
            {"name": "row_count", "passed": True, "message": "ok"},
            {"name": "selector_health", "passed": False, "message": "price empty on 1 row"},
        ],
    }


def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8-sig")


def parquet_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    out = df.copy()
    out["run_date"] = pd.to_datetime(out["run_date"])
    out.to_parquet(buf, index=False)
    return buf.getvalue()


def file_map(paths: dict[str, str], **overrides: bytes) -> dict[str, bytes]:
    """Bytes for every required file of a mode, keyed by path."""
    history = make_history()
    latest = history[history["run_date"] == "2026-12-03"]
    files = {
        paths["latest"]: csv_bytes(latest),
        paths["history"]: parquet_bytes(history),
        paths["changes"]: csv_bytes(make_changes()),
        paths["report"]: json.dumps(make_report()).encode("utf-8"),
    }
    for name, data in overrides.items():
        files[paths[name]] = data
    return files


@pytest.fixture
def cfg():
    return load_config()


@pytest.fixture
def history() -> pd.DataFrame:
    from dashboard.loaders import normalize_products

    return normalize_products(make_history())


@pytest.fixture
def latest(history: pd.DataFrame) -> pd.DataFrame:
    return history[history["run_date"] == history["run_date"].max()].reset_index(drop=True)


@pytest.fixture
def changes() -> pd.DataFrame:
    from dashboard.loaders import normalize_changes

    return normalize_changes(make_changes())


@pytest.fixture
def report() -> dict[str, Any]:
    return make_report()
