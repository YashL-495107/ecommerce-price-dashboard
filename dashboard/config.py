"""Load config.yaml into a small typed object."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = ROOT / "config.yaml"

MODES = ("books", "simulated")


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
    )
