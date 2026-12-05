"""Number and time formatting shared by all pages."""

from __future__ import annotations

from datetime import timedelta

import pandas as pd


def _missing(value: float | None) -> bool:
    return value is None or bool(pd.isna(value))


def fmt_money(value: float | None, symbol: str = "£") -> str:
    if _missing(value):
        return "–"
    sign = "-" if value < 0 else ""
    return f"{sign}{symbol}{abs(value):,.2f}"


def fmt_pct(value: float | None, signed: bool = False) -> str:
    if _missing(value):
        return "–"
    return f"{value:+.1f}%" if signed else f"{value:.1f}%"


def relative_time(delta: timedelta) -> str:
    seconds = delta.total_seconds()
    if seconds < 0:
        return "just now"  # clock skew: never show "in the future"
    minutes = int(seconds // 60)
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
    hours = minutes // 60
    if hours < 48:
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    days = hours // 24
    return f"{days} days ago"
