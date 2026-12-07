"""Load config.yaml into a small typed object."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = ROOT / "config.yaml"

MODES = ("fuel", "books", "simulated")
KINDS = ("books", "fuel")


@dataclass(frozen=True)
class ModeSettings:
    kind: str  # "books" or "fuel": which data contract applies
    currency_symbol: str
    price_decimals: int
    pct_decimals: int
    stale_after_hours: float | None = None  # books: hours since the run date
    stale_after_days: int | None = None  # fuel: days the newest file day may lag today
    history_days: int = 31


@dataclass(frozen=True)
class Config:
    base_url: str
    timeout_seconds: float
    files: dict[str, dict[str, str]]
    fallback_dir: Path
    live_ttl_seconds: int
    retry_after_seconds: int
    stale_after_hours: float
    currency_symbol: str
    modes: dict[str, ModeSettings] = field(default_factory=dict)
    history_ttl_seconds: int = 86400


def load_config(path: Path = DEFAULT_CONFIG_PATH) -> Config:
    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    files = raw["files"]
    for mode in MODES:
        if mode not in files:
            raise ValueError(f"config.yaml: files.{mode} is missing")
    fallback_dir = Path(raw.get("fallback_dir", "fallback_data"))
    if not fallback_dir.is_absolute():
        fallback_dir = path.parent / fallback_dir
    cache = raw.get("cache", {})
    modes = {name: _mode_settings(name, raw.get("modes", {}).get(name)) for name in MODES}
    return Config(
        # DASHBOARD_BASE_URL overrides the source, e.g. file:///... for offline tests.
        base_url=os.environ.get("DASHBOARD_BASE_URL", raw["source"]["base_url"]).rstrip("/"),
        timeout_seconds=float(raw["source"].get("timeout_seconds", 10)),
        files=files,
        fallback_dir=fallback_dir,
        live_ttl_seconds=int(cache.get("live_ttl_seconds", 3600)),
        retry_after_seconds=int(cache.get("retry_after_seconds", 300)),
        stale_after_hours=float(raw.get("stale_after_hours", 36)),
        currency_symbol=str(raw.get("currency_symbol", "£")),
        modes=modes,
        history_ttl_seconds=int(cache.get("history_ttl_seconds", 86400)),
    )


def _mode_settings(name: str, raw: dict[str, Any] | None) -> ModeSettings:
    if not raw:
        raise ValueError(f"config.yaml: modes.{name} is missing")
    kind = str(raw["kind"])
    if kind not in KINDS:
        raise ValueError(f"config.yaml: modes.{name}.kind must be one of {KINDS}")
    stale_h = raw.get("stale_after_hours")
    stale_d = raw.get("stale_after_days")
    return ModeSettings(
        kind=kind,
        currency_symbol=str(raw.get("currency_symbol", "")),
        price_decimals=int(raw.get("price_decimals", 2)),
        pct_decimals=int(raw.get("pct_decimals", 1)),
        stale_after_hours=float(stale_h) if stale_h is not None else None,
        stale_after_days=int(stale_d) if stale_d is not None else None,
        history_days=int(raw.get("history_days", 31)),
    )
