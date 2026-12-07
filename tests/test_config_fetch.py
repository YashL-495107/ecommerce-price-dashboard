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
