"""The committed snapshot must load offline in both modes and respect the contract."""

import pytest

from dashboard.fetch import FetchError, read_fallback
from dashboard.loaders import load_bundle


def offline(path: str) -> bytes:
    raise FetchError(path, "network error: offline (test)")


@pytest.mark.parametrize("mode", ["books", "simulated"])
def test_snapshot_loads_offline(cfg, mode) -> None:
    bundle = load_bundle(mode, cfg, offline, lambda p: read_fallback(cfg.fallback_dir, p))
    assert bundle.source == "fallback"
    assert not bundle.latest.empty and not bundle.history.empty
    assert bundle.problems  # the reason for falling back is kept for the banner
    assert bundle.latest["is_simulated"].all() == (mode == "simulated")


def test_real_snapshot_is_small(cfg) -> None:
    bundle = load_bundle("books", cfg, offline, lambda p: read_fallback(cfg.fallback_dir, p))
    assert len(bundle.latest) <= 50


def test_simulated_snapshot_has_run_log_with_fail_day(cfg) -> None:
    bundle = load_bundle("simulated", cfg, offline, lambda p: read_fallback(cfg.fallback_dir, p))
    assert bundle.run_log is not None
    fails = bundle.run_log[bundle.run_log["status"] == "FAIL"]
    assert len(fails) >= 1
    assert fails["error_message"].astype(str).str.startswith("[SIMULATED]").all()
