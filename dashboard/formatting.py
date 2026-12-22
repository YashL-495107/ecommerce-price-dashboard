"""Number and time formatting shared by all pages."""

from __future__ import annotations

from datetime import timedelta

import pandas as pd


def _missing(value: float | None) -> bool:
    return value is None or bool(pd.isna(value))


def fmt_money(value: float | None, symbol: str = "£", decimals: int = 2) -> str:
    if _missing(value):
        return "–"
    sign = "-" if value < 0 else ""
    return f"{sign}{symbol}{abs(value):,.{decimals}f}"


def fmt_pct(value: float | None, signed: bool = False, decimals: int = 1) -> str:
    if _missing(value):
        return "–"
    return f"{value:+.{decimals}f}%" if signed else f"{value:.{decimals}f}%"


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
