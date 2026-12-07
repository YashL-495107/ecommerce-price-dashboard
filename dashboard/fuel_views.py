"""Fuel-only calculations: KPIs, per-fuel medians, outages, fuel-type stats, attribution.

Rules agreed with the user:
- no average across fuel types anywhere (Gazole and E85 are different products);
- out-of-stock rows have no price, so price figures use priced rows only;
- outages are described as the data gives them; no guessing at causes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from typing import Any

import pandas as pd

from dashboard.transforms import has_anomaly

# Fixed display order (diesel first, then petrol grades, then the alternative fuels).
FUEL_ORDER: tuple[str, ...] = ("Gazole", "E10", "SP95", "SP98", "E85", "GPLc")
HEADLINE_FUEL = "Gazole"
RECENT_OUTAGE_DAYS = 30

BUCKET_RECENT = f"Started in the last {RECENT_OUTAGE_DAYS} days"
BUCKET_OLDER = f"Older than {RECENT_OUTAGE_DAYS} days"
BUCKET_UNKNOWN = "Start date not given"
BUCKETS: tuple[str, ...] = (BUCKET_RECENT, BUCKET_OLDER, BUCKET_UNKNOWN)


def fuel_order(categories: list[str] | pd.Index | pd.Series) -> list[str]:
    """Known fuels in FUEL_ORDER, then anything new from the source alphabetically."""
    present = set(map(str, categories))
    known = [f for f in FUEL_ORDER if f in present]
    return known + sorted(present - set(FUEL_ORDER))


@dataclass(frozen=True)
class FuelKpis:
    prices_tracked: int  # station + fuel rows
    stations: int
    departments: int
    median_headline: float  # median Gazole price, NaN when none
    pct_available: float
    price_changes: int
    anomalies: int
    status: str


def compute_fuel_kpis(
    latest: pd.DataFrame, changes: pd.DataFrame, report: dict[str, Any]
) -> FuelKpis:
    n = len(latest)
    headline = latest.loc[latest["category"] == HEADLINE_FUEL, "price"].dropna()
    return FuelKpis(
        prices_tracked=int(latest["product_id"].nunique()),
        stations=int(latest["station_id"].nunique()),
        departments=int(latest["department"].nunique()),
        median_headline=float(headline.median()) if not headline.empty else math.nan,
        pct_available=float((latest["stock_status"] == "IN_STOCK").sum() / n * 100)
        if n
        else math.nan,
        price_changes=int((changes["change_type"] == "PRICE_CHANGE").sum()),
        anomalies=int(has_anomaly(latest).sum()),
        status=str(report.get("status", "UNKNOWN")).upper(),
    )


def median_per_fuel(latest: pd.DataFrame) -> pd.DataFrame:
    """One row per fuel: median price over priced rows and how many prices that covers."""
    priced = latest.dropna(subset=["price"])
    out = priced.groupby("category")["price"].agg(median="median", prices="count").reset_index()
    order = fuel_order(out["category"])
    return out.set_index("category").loc[order].reset_index()


def prices_per_day(history: pd.DataFrame) -> pd.DataFrame:
    """Priced station + fuel rows per daily file (out-of-stock rows have no price)."""
    priced = history.dropna(subset=["price"])
    out = priced.groupby("run_date")["product_id"].nunique().reset_index(name="products")
    return out.sort_values("run_date").reset_index(drop=True)


def fuel_type_stats(latest: pd.DataFrame) -> pd.DataFrame:
    """Per fuel: rows, stations, median and mean price (priced rows), % available."""
    df = latest.assign(_available=latest["stock_status"] == "IN_STOCK")
    out = df.groupby("category").agg(
        prices=("product_id", "nunique"),
        stations=("station_id", "nunique"),
        median_price=("price", "median"),
        mean_price=("price", "mean"),
        pct_available=("_available", "mean"),
    )
    out["pct_available"] = out["pct_available"] * 100
    order = fuel_order(out.index)
    return out.loc[order].reset_index()


# ---------- outages ----------

OUTAGE_EVENT_COLUMNS = ["product_id", "title", "category", "department", "new_price"]


def outage_events(changes: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(outages that started, outages that ended) in the latest run."""
    cols = [c for c in OUTAGE_EVENT_COLUMNS if c in changes.columns]
    started = changes[changes["change_type"] == "OUT_OF_STOCK"][cols]
    ended = changes[changes["change_type"] == "BACK_IN_STOCK"][cols]
    return started.reset_index(drop=True), ended.reset_index(drop=True)


def ongoing_outages(latest: pd.DataFrame, as_of: pd.Timestamp | None = None) -> pd.DataFrame:
    """Rows out of stock now, with how long ago the outage started and a neutral bucket.

    Age is measured against the day the official file covers (latest run_date), not today,
    so the split stays stable however late the page is opened.
    """
    rows = latest[latest["stock_status"] == "OUT_OF_STOCK"]
    if as_of is None:
        as_of = latest["run_date"].max()
    since = pd.to_datetime(rows["shortage_since"], errors="coerce", utc=True)
    since_day = since.dt.tz_localize(None).dt.normalize()
    days = (pd.Timestamp(as_of).normalize() - since_day).dt.days
    bucket = pd.Series(BUCKET_UNKNOWN, index=rows.index, dtype="object")
    bucket[days.notna() & (days <= RECENT_OUTAGE_DAYS)] = BUCKET_RECENT
    bucket[days.notna() & (days > RECENT_OUTAGE_DAYS)] = BUCKET_OLDER
    out = pd.DataFrame(
        {
            "product_id": rows["product_id"],
            "title": rows["title"],
            "category": rows["category"],
            "department": rows["department"],
            "shortage_since": since_day,
            "days_out": days.astype("Int64"),
            "bucket": bucket,
        }
    )
    return out.sort_values(["days_out", "title"], na_position="last").reset_index(drop=True)


# ---------- attribution ----------


@dataclass(frozen=True)
class Attribution:
    name: str
    page: str
    licence: str
    licence_url: str
    last_modified: str  # "YYYY-MM-DD HH:MM UTC", or the raw text if it can't be parsed


def attribution(report: dict[str, Any]) -> Attribution | None:
    """Attribution required by the Licence Ouverte, from the fuel report's `source` block."""
    src = report.get("source")
    if not isinstance(src, dict):
        return None
    raw = str(src.get("last_modified") or "")
    try:
        stamp = parsedate_to_datetime(raw)
        last_modified = pd.Timestamp(stamp).tz_convert("UTC").strftime("%Y-%m-%d %H:%M UTC")
    except (TypeError, ValueError):
        last_modified = raw or "not given"
    return Attribution(
        name=str(src.get("name", "")),
        page=str(src.get("page", "")),
        licence=str(src.get("licence", "")),
        licence_url=str(src.get("licence_url", "")),
        last_modified=last_modified,
    )


def attribution_markdown(a: Attribution) -> str:
    return (
        f"Source: [{a.name}]({a.page}) · Licence: [{a.licence}]({a.licence_url}) · "
        f"Publisher's file last updated {a.last_modified}. "
        "Figures are derived from this data by the dashboard."
    )


# ---------- station map ----------

# One blue hue, light (cheaper) to dark (dearer). Colour is never the only cue: the legend
# lists the price range of each shade and the tooltip shows the exact price.
MAP_SHADES: tuple[tuple[int, int, int], ...] = (
    (198, 222, 248),
    (148, 192, 240),
    (91, 155, 230),
    (37, 125, 224),
    (18, 80, 154),
)


@dataclass(frozen=True)
class MapData:
    points: pd.DataFrame  # one row per station with a price for the fuel
    legend: list[tuple[tuple[int, int, int], str]]  # (colour, "€1.650 – €1.712")
    out_of_stock: int  # stations listing the fuel as out of stock (not drawn)
    no_coordinates: int  # priced stations without usable coordinates (not drawn)


def map_points(latest: pd.DataFrame, fuel: str, symbol: str = "€", decimals: int = 3) -> MapData:
    """Stations selling `fuel` with a price, binned into up to 5 equal-count price bands."""
    rows = latest[latest["category"] == fuel]
    out_of_stock = int((rows["stock_status"] == "OUT_OF_STOCK").sum())
    priced = rows.dropna(subset=["price"])
    has_xy = priced["latitude"].between(-90, 90) & priced["longitude"].between(-180, 180)
    no_xy = int((~has_xy).sum())
    pts = priced[has_xy].copy()
    if pts.empty:
        return MapData(pts, [], out_of_stock, no_xy)

    n_bins = min(len(MAP_SHADES), pts["price"].nunique())
    if n_bins > 1:
        bins = pd.qcut(pts["price"], q=n_bins, labels=False, duplicates="drop")
        n_bins = int(bins.max()) + 1
    else:
        bins = pd.Series(0, index=pts.index)
    # Spread the used bins over the whole ramp so 2 or 3 bands still look different.
    shade_idx = [round(i * (len(MAP_SHADES) - 1) / max(n_bins - 1, 1)) for i in range(n_bins)]
    pts["bin"] = bins.astype(int)
    pts["color"] = pts["bin"].map(lambda b: list(MAP_SHADES[shade_idx[b]]))

    def money(v: float) -> str:
        return f"{symbol}{v:.{decimals}f}"

    legend = []
    for b in range(n_bins):
        band = pts.loc[pts["bin"] == b, "price"]
        text = (
            money(band.min())
            if band.min() == band.max()
            else f"{money(band.min())} – {money(band.max())}"
        )
        legend.append((MAP_SHADES[shade_idx[b]], f"{text} · {len(band):,}"))

    pts["price_text"] = pts["price"].map(lambda v: f"{money(v)}/L")
    updated = pd.to_datetime(pts["price_updated_at"], errors="coerce", utc=True)
    pts["updated_text"] = updated.dt.strftime("%Y-%m-%d %H:%M UTC").fillna("not given")
    keep = ["title", "department", "latitude", "longitude", "price", "price_text",
            "updated_text", "color"]  # fmt: skip
    return MapData(pts[keep].reset_index(drop=True), legend, out_of_stock, no_xy)


def fit_view(points: pd.DataFrame, width_px: int = 700, height_px: int = 560) -> dict[str, float]:
    """Centre and zoom that show every point (web-Mercator, deck.gl 512 px tiles, 20% padding).

    pydeck's compute_view centres on the mean, which cuts off outliers such as Nord when
    most stations are in the south.
    """
    lat_min, lat_max = points["latitude"].min(), points["latitude"].max()
    lon_min, lon_max = points["longitude"].min(), points["longitude"].max()
    lat_mid = (lat_min + lat_max) / 2
    lon_span = max(lon_max - lon_min, 0.05) * 1.2
    # Latitude degrees look taller on the map the further from the equator.
    lat_span = max(lat_max - lat_min, 0.05) * 1.2 / math.cos(math.radians(lat_mid))
    zoom_lon = math.log2(width_px * 360 / (512 * lon_span))
    zoom_lat = math.log2(height_px * 360 / (512 * lat_span))
    zoom = max(3.0, min(12.0, min(zoom_lon, zoom_lat)))
    return {"latitude": lat_mid, "longitude": (lon_min + lon_max) / 2, "zoom": zoom}
