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
    stale_message: str = ""  # what the warning says, when is_stale


def describe_freshness(
    latest: pd.DataFrame,
    now: pd.Timestamp,
    mode: str,
    source: str,
    stale_after_hours: float | None = 36,
    stale_after_days: int | None = None,
    kind: str = "books",
) -> Freshness:
    """Rules:
    - fallback: say it's a bundled snapshot; never imply it's live; no stale warning
      (the fallback banner already says live data is unavailable).
    - simulated: dates are fixed in the past, so no stale warning (the banner covers it).
    - books + live: "Data as of <run_date> (UTC), last scraped <relative>"; warn if the
      latest run_date is older than `stale_after_hours`.
    - fuel + live: "Prices for <run_date> (official daily file), downloaded <relative>".
      run_date is the day the file covers (normally yesterday), so the warning follows
      sample 1's own rule: the newest file day is more than `stale_after_days` days old.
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
    if kind == "fuel":
        text = f"Prices for {date_str} (official daily file)"
        if not pd.isna(scraped):
            text += f", downloaded {relative_time(now_utc - scraped)}"
        lag_days = (now_utc.tz_localize(None).normalize() - run_date.normalize()).days
        limit = stale_after_days if stale_after_days is not None else 2
        message = (
            f"The newest official file is for {date_str}, {lag_days} days ago. "
            "The pipeline normally adds yesterday's file every morning."
        )
        return Freshness(text, lag_days > limit, age_hours, message if lag_days > limit else "")

    text = f"Data as of {date_str} (UTC)"
    if not pd.isna(scraped):
        text += f", last scraped {relative_time(now_utc - scraped)}"
    limit_h = stale_after_hours if stale_after_hours is not None else 36
    stale = age_hours > limit_h
    message = (
        f"The latest run is {age_hours:.0f} hours old (the scraper normally runs daily)."
        if stale
        else ""
    )
    return Freshness(text, stale, age_hours, message)
