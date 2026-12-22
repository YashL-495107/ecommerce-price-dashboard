"""Business calculations: KPIs, price movers, stock events, category stats."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import pandas as pd

# LOW_STOCK items can still be bought, so they count as "in stock".
IN_STOCK_STATUSES: tuple[str, ...] = ("IN_STOCK", "LOW_STOCK")


@dataclass(frozen=True)
class Kpis:
    products: int
    avg_price: float  # NaN when there are no priced products
    pct_in_stock: float  # NaN when there are no products
    price_changes: int
    anomalies: int
    status: str


def has_anomaly(df: pd.DataFrame) -> pd.Series:
    return df["anomaly_flags"].fillna("").str.strip() != ""


def compute_kpis(latest: pd.DataFrame, changes: pd.DataFrame, report: dict[str, Any]) -> Kpis:
    n = len(latest)
    in_stock = latest["stock_status"].isin(IN_STOCK_STATUSES).sum()
    return Kpis(
        products=int(latest["product_id"].nunique()),
        avg_price=float(latest["price"].mean()) if n else math.nan,
        pct_in_stock=float(in_stock / n * 100) if n else math.nan,
        price_changes=int((changes["change_type"] == "PRICE_CHANGE").sum()),
        anomalies=int(has_anomaly(latest).sum()),
        status=str(report.get("status", "UNKNOWN")).upper(),
    )


def products_per_run(history: pd.DataFrame) -> pd.DataFrame:
    out = history.groupby("run_date")["product_id"].nunique().reset_index(name="products")
    return out.sort_values("run_date").reset_index(drop=True)


def history_span_days(history: pd.DataFrame) -> int:
    """Days between the first and last run in history (0 with a single run)."""
    dates = history["run_date"].dropna()
    if dates.empty:
        return 0
    return int((dates.max() - dates.min()).days)


def clamp_days(requested: int, available: int) -> tuple[int, bool]:
    """Limit the look-back window to the history we have. Returns (days, was_clamped)."""
    if requested > available:
        return available, True
    return requested, False


MOVER_COLUMNS = [
    "product_id", "title", "category", "from_date", "to_date",
    "old_price", "new_price", "change", "pct_change",
]  # fmt: skip


def price_movers(history: pd.DataFrame, days: int) -> pd.DataFrame:
    """Price change per product between the run `days` ago and the latest run.

    The baseline is the last run on or before (latest - days), so a missed run day
    doesn't break the comparison. Only products present in both runs, with a real
    change, are returned. Sorted from biggest drop to biggest rise (by %).
    """
    dates = history["run_date"].dropna()
    if dates.empty or days <= 0:
        return pd.DataFrame(columns=MOVER_COLUMNS)
    to_date = dates.max()
    candidates = dates[dates <= to_date - pd.Timedelta(days=days)]
    from_date = candidates.max() if not candidates.empty else dates.min()
    if from_date == to_date:
        return pd.DataFrame(columns=MOVER_COLUMNS)

    start = history[history["run_date"] == from_date].drop_duplicates("product_id")
    end = history[history["run_date"] == to_date].drop_duplicates("product_id")
    merged = start[["product_id", "price"]].merge(
        end[["product_id", "title", "category", "price"]],
        on="product_id",
        suffixes=("_old", "_new"),
    )
    merged = merged.dropna(subset=["price_old", "price_new"])
    merged = merged[merged["price_old"] != merged["price_new"]]
    out = pd.DataFrame(
        {
            "product_id": merged["product_id"],
            "title": merged["title"],
            "category": merged["category"],
            "from_date": from_date,
            "to_date": to_date,
            "old_price": merged["price_old"],
            "new_price": merged["price_new"],
            "change": merged["price_new"] - merged["price_old"],
            "pct_change": (merged["price_new"] - merged["price_old"]) / merged["price_old"] * 100,
        }
    )
    return out.sort_values("pct_change").reset_index(drop=True)[MOVER_COLUMNS]


def biggest_drops(movers: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    return movers[movers["change"] < 0].nsmallest(n, "pct_change").reset_index(drop=True)


def biggest_rises(movers: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    return movers[movers["change"] > 0].nlargest(n, "pct_change").reset_index(drop=True)


def product_labels(df: pd.DataFrame) -> dict[str, str]:
    """Searchable select-box labels -> product_id. Duplicate titles get their id appended."""
    products = df.drop_duplicates("product_id").sort_values("title")
    dupes = products["title"].duplicated(keep=False)
    labels: dict[str, str] = {}
    for title, pid, dupe in zip(products["title"], products["product_id"], dupes, strict=True):
        labels[f"{title} ({pid})" if dupe else str(title)] = str(pid)
    return labels


def price_history(history: pd.DataFrame, product_id: str) -> pd.DataFrame:
    rows = history[history["product_id"] == product_id]
    cols = ["run_date", "price", "stock_status"]
    return rows[cols].drop_duplicates("run_date").sort_values("run_date").reset_index(drop=True)


def stock_events(changes: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(went out of stock, came back in stock) in the latest run."""
    cols = ["product_id", "title", "old_stock", "new_stock", "new_price"]
    out = changes[changes["change_type"] == "OUT_OF_STOCK"][cols].reset_index(drop=True)
    back = changes[changes["change_type"] == "BACK_IN_STOCK"][cols].reset_index(drop=True)
    return out, back


def low_stock(latest: pd.DataFrame) -> pd.DataFrame:
    """Items the pipeline (sample 1) marks LOW_STOCK (<= 5 units). No threshold of our own."""
    cols = ["product_id", "title", "category", "price", "stock_qty"]
    rows = latest[latest["stock_status"] == "LOW_STOCK"]
    return rows.sort_values(["stock_qty", "title"])[cols].reset_index(drop=True)


def category_stats(latest: pd.DataFrame) -> pd.DataFrame:
    df = latest.assign(_in_stock=latest["stock_status"].isin(IN_STOCK_STATUSES))
    out = df.groupby("category").agg(
        products=("product_id", "nunique"),
        avg_price=("price", "mean"),
        avg_rating=("rating", "mean"),
        pct_in_stock=("_in_stock", "mean"),
    )
    out["pct_in_stock"] = out["pct_in_stock"] * 100
    return out.reset_index().sort_values(["products", "category"], ascending=[False, True])


def window_flags(history: pd.DataFrame, movers: pd.DataFrame) -> pd.Series:
    """Pipeline anomaly flags each mover carried on any day in its comparison window
    (`;`-joined, empty when none). Rows are kept either way: the flag is context, not a filter.
    """
    if movers.empty or "anomaly_flags" not in history.columns:
        return pd.Series("", index=movers.index, dtype="object")
    start, end = movers["from_date"].iloc[0], movers["to_date"].iloc[0]
    in_window = history[
        (history["run_date"] >= start)
        & (history["run_date"] <= end)
        & (history["anomaly_flags"].fillna("").str.strip() != "")
    ]
    by_product: dict[str, set[str]] = {}
    for pid, value in zip(in_window["product_id"], in_window["anomaly_flags"], strict=True):
        by_product.setdefault(str(pid), set()).update(f for f in str(value).split(";") if f)
    # Built as plain text on purpose: mapping through an empty result gives a numeric column in
    # pandas 3.1, which then refuses "" as a fill value.
    return pd.Series(
        [";".join(sorted(by_product.get(str(pid), ()))) for pid in movers["product_id"]],
        index=movers.index,
        dtype="object",
    )
