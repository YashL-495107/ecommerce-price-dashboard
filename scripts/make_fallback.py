"""Rebuild fallback_data/ from sample 1's live files.

Real data: the first 50 products of latest.csv, plus those same products' rows in history
and changes (so the pages still work offline). The report and run log are copied unchanged.
Simulated data: copied in full (including its run log), because demo mode needs the movement.
Fuel data: 12 stations per department (stations from the latest changes first, so the
movement and outage pages have something to show), every fuel those stations sell, and their
rows in each daily history file. The fuel report and run log are copied unchanged.

Run from the repo root:  python scripts/make_fallback.py
"""

from __future__ import annotations

import io
import json
import logging
import sys
from collections.abc import Callable
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dashboard.config import load_config  # noqa: E402
from dashboard.fetch import FetchError, build_url, fetch_live  # noqa: E402

REAL_PRODUCTS = 50
FUEL_STATIONS_PER_DEPARTMENT = 12

logger = logging.getLogger("make_fallback")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    cfg = load_config()

    def get(path: str) -> bytes:
        return fetch_live(build_url(cfg.base_url, path), cfg.timeout_seconds)

    def target(path: str) -> Path:
        out = cfg.fallback_dir / path
        out.parent.mkdir(parents=True, exist_ok=True)
        return out

    real = cfg.files["books"]
    latest = pd.read_csv(io.BytesIO(get(real["latest"])), encoding="utf-8-sig", dtype=str)
    latest = latest.head(REAL_PRODUCTS)
    keep = set(latest["product_id"])
    latest.to_csv(target(real["latest"]), index=False, encoding="utf-8-sig")

    history = pd.read_parquet(io.BytesIO(get(real["history"])))
    history[history["product_id"].isin(keep)].to_parquet(target(real["history"]), index=False)

    changes = pd.read_csv(io.BytesIO(get(real["changes"])), encoding="utf-8-sig", dtype=str)
    changes = changes[changes["product_id"].isin(keep)]
    changes.to_csv(target(real["changes"]), index=False, encoding="utf-8-sig")

    target(real["report"]).write_bytes(get(real["report"]))
    # The real run log is copied whole: it describes runs, not products, and is small.
    try:
        target(real["run_log"]).write_bytes(get(real["run_log"]))
    except FetchError as exc:
        logger.warning("real run log not copied (%s)", exc.reason)

    write_fuel_slice(cfg.files["fuel"], get, target)

    for name, path in cfg.files["simulated"].items():
        target(path).write_bytes(get(path))
        logger.info("copied simulated %s", name)

    logger.info("fallback snapshot written to %s", cfg.fallback_dir)


def write_fuel_slice(
    paths: dict[str, str], get: Callable[[str], bytes], target: Callable[[str], Path]
) -> None:
    def read_csv(data: bytes) -> pd.DataFrame:
        return pd.read_csv(io.BytesIO(data), encoding="utf-8-sig", dtype=str)

    latest = read_csv(get(paths["latest"]))
    changes = read_csv(get(paths["changes"]))
    changed = set(changes["station_id"]) if "station_id" in changes else set()
    if not changed:
        # changes_latest.csv carries product_id ("<station>-<fuel>"), not always station_id.
        by_product = latest.set_index("product_id")["station_id"]
        changed = set(by_product.reindex(changes["product_id"]).dropna())

    stations: list[str] = []
    for _, group in latest.groupby("department_code", sort=True):
        ids = sorted(group["station_id"].unique())
        first = [i for i in ids if i in changed][: FUEL_STATIONS_PER_DEPARTMENT // 2]
        rest = [i for i in ids if i not in first]
        stations += (first + rest)[:FUEL_STATIONS_PER_DEPARTMENT]
    keep_stations = set(stations)

    latest = latest[latest["station_id"].isin(keep_stations)]
    keep = set(latest["product_id"])
    latest.to_csv(target(paths["latest"]), index=False, encoding="utf-8-sig")
    changes[changes["product_id"].isin(keep)].to_csv(
        target(paths["changes"]), index=False, encoding="utf-8-sig"
    )
    target(paths["report"]).write_bytes(get(paths["report"]))
    run_log_bytes = get(paths["run_log"])
    target(paths["run_log"]).write_bytes(run_log_bytes)

    # Same discovery rule as the app: the manifest if published, else the PASS days.
    run_log = read_csv(run_log_bytes)
    days = sorted(run_log.loc[run_log["status"].str.upper() == "PASS", "run_date"].unique())
    try:
        manifest = json.loads(get(paths["history_manifest"]).decode("utf-8-sig"))
        days = [f["run_date"] for f in manifest["files"]]
        logger.info("fuel history days from the manifest")
    except FetchError as exc:
        logger.info("no fuel manifest (%s); using run-log PASS days", exc.reason)
        manifest = None

    written = []
    for day in days:
        path = f"{paths['history_dir']}/{day}.parquet"
        try:
            df = pd.read_parquet(io.BytesIO(get(path)))
        except FetchError as exc:
            logger.warning("fuel history %s not copied (%s)", day, exc.reason)
            continue
        df[df["product_id"].isin(keep)].to_parquet(target(path), index=False)
        written.append(day)
    if manifest is not None:
        files = [{"run_date": d, "path": f"{d}.parquet"} for d in written]
        body = {"updated_at": manifest.get("updated_at"), "files": files}
        target(paths["history_manifest"]).write_text(json.dumps(body, indent=1), "utf-8")
    logger.info(
        "fuel slice: %d stations, %d rows, %d history days",
        len(keep_stations),
        len(latest),
        len(written),
    )


if __name__ == "__main__":
    main()
