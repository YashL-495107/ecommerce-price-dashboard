from pathlib import Path

import pytest

from dashboard import fetch
from dashboard.config import load_config


def test_load_config_has_both_modes() -> None:
    cfg = load_config()
    assert cfg.base_url.startswith("https://raw.githubusercontent.com/")
    assert {"latest", "history", "changes", "report"} <= set(cfg.files["books"])
    assert {"latest", "history", "changes", "report"} <= set(cfg.files["simulated"])
    assert cfg.fallback_dir.is_absolute()


def test_build_url_joins_cleanly() -> None:
    assert fetch.build_url("https://x.org/a/", "/data/latest.csv") == (
        "https://x.org/a/data/latest.csv"
    )


def test_fetch_live_wraps_network_errors() -> None:
    # Port 9 on localhost: nothing listens, so the connection fails fast.
    with pytest.raises(fetch.FetchError):
        fetch.fetch_live("http://127.0.0.1:9/nothing.csv", timeout=2)


def test_read_fallback(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "x.csv").write_bytes(b"a,b\n1,2\n")
    assert fetch.read_fallback(tmp_path, "data/x.csv") == b"a,b\n1,2\n"
    with pytest.raises(FileNotFoundError):
        fetch.read_fallback(tmp_path, "data/missing.csv")


def test_mode_settings() -> None:
    cfg = load_config()
    assert list(cfg.modes) == ["fuel", "books", "simulated"]
    fuel = cfg.modes["fuel"]
    assert (fuel.kind, fuel.currency_symbol, fuel.price_decimals, fuel.pct_decimals) == (
        "fuel", "€", 3, 2,
    )  # fmt: skip
    assert fuel.stale_after_days == 2
    assert cfg.modes["books"].stale_after_hours == 36


def test_only_daily_history_files_are_cached_for_a_day() -> None:
    from dashboard.cache import is_immutable

    assert is_immutable("data/fuel/history/2026-12-06.parquet")
    assert not is_immutable("data/fuel/history/index.json")  # rewritten every run
    assert not is_immutable("data/fuel/latest.csv")
    assert not is_immutable("data/history.parquet")  # books history is rewritten daily
