"""Rebuild fallback_data/ from sample 1's live files.

Real data: the first 50 products of latest.csv, plus those same products' rows in history
and changes (so the pages still work offline). The report and run log are copied unchanged.
Simulated data: copied in full (including its run log), because demo mode needs the movement.

Run from the repo root:  python scripts/make_fallback.py
"""

from __future__ import annotations

import io
import logging
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dashboard.config import load_config  # noqa: E402
from dashboard.fetch import FetchError, build_url, fetch_live  # noqa: E402

REAL_PRODUCTS = 50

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

    for name, path in cfg.files["simulated"].items():
        target(path).write_bytes(get(path))
        logger.info("copied simulated %s", name)

    logger.info("fallback snapshot written to %s", cfg.fallback_dir)


if __name__ == "__main__":
    main()
