"""Small fuel fixtures shaped like sample 1's fuel output contract."""

from __future__ import annotations

import io
import json
from typing import Any

import pandas as pd

from dashboard.contract import FUEL_CHANGE_COLUMNS, FUEL_HISTORY_COLUMNS, FUEL_PRODUCT_COLUMNS

STATIONS = [
    # station_id, postcode, city, department_code, department, lat, lon
    ("1000001", "01000", "Bourg-en-Bresse", "01", "Ain", 46.2, 5.22),
    ("13000001", "13004", "Marseille", "13", "Bouches-du-Rhône", 43.31, 5.40),
]
FUELS = {"Gazole": 1.900, "E85": 0.860}
DAYS = ["2026-12-04", "2026-12-05", "2026-12-06"]


def label(fuel: str, st: tuple) -> str:
    return f"{fuel} · {st[1]} {st[2]} · #{st[0]}"


def fuel_latest() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for st in STATIONS:
        for fuel, price in FUELS.items():
            out = st[0] == "13000001" and fuel == "E85"
            rows.append({
                "product_id": f"{st[0]}-{fuel}", "station_id": st[0], "title": label(fuel, st),
                "brand": None, "category": fuel, "price": None if out else price,
                "currency": "EUR", "unit": "litre",
                "stock_status": "OUT_OF_STOCK" if out else "IN_STOCK",
                "shortage_since": "2026-12-06T08:00:00Z" if out else None,
                "price_updated_at": None if out else "2026-12-06T07:00:00Z",
                "address": "1 Rue X", "postcode": st[1], "city": st[2],
                "department_code": st[3], "department": st[4], "region_code": "84",
                "region": "Auvergne-Rhône-Alpes", "latitude": st[5], "longitude": st[6],
                "road_type": "road", "station_closed": False,
                "scraped_at": "2026-12-07T06:30:00Z", "run_date": DAYS[-1], "anomaly_flags": "",
            })  # fmt: skip
    return pd.DataFrame(rows, columns=list(FUEL_PRODUCT_COLUMNS))


def fuel_history_day(day: str, bump: float = 0.0) -> pd.DataFrame:
    latest = fuel_latest()
    df = latest[[c for c in FUEL_HISTORY_COLUMNS if c != "run_date"]].copy()
    df.insert(0, "run_date", pd.Timestamp(day))
    df["price"] = df["price"].astype("float64") + bump
    for col in ("shortage_since", "price_updated_at"):
        df[col] = pd.to_datetime(df[col], utc=True)
    return df


def fuel_changes() -> pd.DataFrame:
    rows = [
        ["2026-12-06", "2026-12-05", "1000001-Gazole", label("Gazole", STATIONS[0]),
         "PRICE_CHANGE", 1.95, 1.90, -2.56, "IN_STOCK", "IN_STOCK", False, "Gazole", "01", "Ain"],
        ["2026-12-06", "2026-12-05", "13000001-E85", label("E85", STATIONS[1]),
         "OUT_OF_STOCK", 0.86, None, None, "IN_STOCK", "OUT_OF_STOCK", False, "E85", "13",
         "Bouches-du-Rhône"],
    ]  # fmt: skip
    return pd.DataFrame(rows, columns=list(FUEL_CHANGE_COLUMNS))


def fuel_report(**overrides: Any) -> dict[str, Any]:
    report: dict[str, Any] = {
        "status": "PASS", "run_date": DAYS[-1], "rows_scraped": 36000, "rows_clean": 36000,
        "rows_dropped": 0, "dropped_by_reason": {}, "duplicates_removed": 0,
        "null_rate": {"brand": 1.0, "price": 0.1, "shortage_since": 0.9, "department": 0.0001},
        "anomalies_found": 0, "anomalies_by_flag": {}, "changes_by_type": {"PRICE_CHANGE": 1},
        "prev_run_date": DAYS[-2],
        "checks": [{"name": "source_published", "passed": True, "message": "ok"}],
        "source": {
            "name": "Ministère de l'Économie (DGCCRF) – Prix des carburants",
            "page": "https://www.prix-carburants.gouv.fr/rubrique/opendata/",
            "licence": "Licence Ouverte / Open Licence v2.0 (Etalab)",
            "licence_url": "https://www.etalab.gouv.fr/licence-ouverte",
            "last_modified": "Sun, 06 Dec 2026 23:27:08 GMT",
        },
        "stale_price_share": 0.22, "stale_price_days": 7, "rows_in_scope": 4,
    }  # fmt: skip
    report.update(overrides)
    return report


def fuel_run_log() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "run_date": ["2026-12-03", *DAYS, "2026-12-07"],
            "status": ["FAIL", "PASS", "SKIPPED", "PASS", "SKIPPED"],
            "rows_clean": [0, 36000, 0, 36000, 0],
            "failed_checks": ["price_validity", "", "source_published", "", "source_published"],
            "error_message": ["prices out of range", "", "file not published", "", "late"],
        }
    )


def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8-sig")


def parquet_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_parquet(buf, index=False)
    return buf.getvalue()


def manifest_bytes(days: list[str], rows: list[int] | None = None) -> bytes:
    """data/fuel/history/index.json in sample 1's format (version 1)."""
    rows = rows if rows is not None else [4] * len(days)
    files = [
        {"date": d, "file": f"{d}.parquet", "rows": n, "bytes": 60000}
        for d, n in zip(days, rows, strict=True)
    ]
    return json.dumps(
        {
            "version": 1,
            "generated_at": "2026-12-07T06:21:04Z",
            "description": "Fuel price history: one Parquet file per run date",
            "count": len(files),
            "first_date": days[0] if days else None,
            "last_date": days[-1] if days else None,
            "total_rows": sum(rows),
            "files": files,
        }
    ).encode()


def fuel_files(paths: dict[str, str], **overrides: bytes) -> dict[str, bytes]:
    """Every fuel file keyed by path. History exists for the PASS days (12-04 and 12-06)."""
    files = {
        paths["latest"]: csv_bytes(fuel_latest()),
        paths["changes"]: csv_bytes(fuel_changes()),
        paths["report"]: json.dumps(fuel_report()).encode("utf-8"),
        paths["run_log"]: csv_bytes(fuel_run_log()),
        f"{paths['history_dir']}/2026-12-04.parquet": parquet_bytes(
            fuel_history_day(DAYS[0], 0.05)
        ),
        f"{paths['history_dir']}/2026-12-06.parquet": parquet_bytes(fuel_history_day(DAYS[2])),
    }
    for key, data in overrides.items():
        files[paths.get(key, key)] = data
    return files
