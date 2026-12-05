"""The "Data as of ..." line and the stale-data warning."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from dashboard.formatting import relative_time


@dataclass(frozen=True)
class Freshness:
    text: str
    is_stale: bool  # show the stale warning
    age_hours: float | None


def describe_freshness(
    latest: pd.DataFrame,
    now: pd.Timestamp,
    mode: str,
    source: str,
    stale_after_hours: float,
) -> Freshness:
    """Rules:
    - fallback: say it's a bundled snapshot; never imply it's live; no stale warning
      (the fallback banner already says live data is unavailable).
    - simulated: dates are fixed in the past, so no stale warning (the banner covers it).
    - real + live: "Data as of <run_date> (UTC), last scraped <relative>"; warn if the
      latest run_date is older than `stale_after_hours`.
    """
    run_date = latest["run_date"].max() if not latest.empty else pd.NaT
    if pd.isna(run_date):
        return Freshness("Data date unknown", is_stale=False, age_hours=None)
    date_str = run_date.strftime("%Y-%m-%d")
    now_utc = now.tz_convert("UTC") if now.tzinfo else now.tz_localize("UTC")
    age_hours = (now_utc.tz_localize(None) - run_date).total_seconds() / 3600

    if source == "fallback":
        text = f"Showing bundled snapshot from {date_str}, live data unavailable"
        return Freshness(text, is_stale=False, age_hours=age_hours)
    if mode == "simulated":
        return Freshness(f"Simulated data as of {date_str}", is_stale=False, age_hours=age_hours)

    scraped = latest["scraped_at"].max()
    text = f"Data as of {date_str} (UTC)"
    if not pd.isna(scraped):
        text += f", last scraped {relative_time(now_utc - scraped)}"
    return Freshness(text, is_stale=age_hours > stale_after_hours, age_hours=age_hours)
