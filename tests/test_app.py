"""Smoke test: every page renders in both modes, live and offline, without exceptions.

"Live" is served from the bundled snapshot via a file:// base URL, so tests never touch the
network and stay deterministic.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
PAGES = [
    "app_pages/overview.py",
    "app_pages/quality.py",
    "app_pages/movement.py",
    "app_pages/stock.py",
    "app_pages/categories.py",
    "app_pages/download.py",
]
MODES = {"books": "Real data (live, updated daily)", "simulated": "Simulated demo"}
SIM_TEXT = "SIMULATED DATA"


@pytest.fixture(params=["live", "offline"])
def source(request, monkeypatch) -> str:
    # Offline: nothing listens on port 9, so every download fails.
    live = (ROOT / "fallback_data").as_uri()
    url = live if request.param == "live" else "http://127.0.0.1:9"
    import dashboard.cache as cache

    monkeypatch.setattr(cache, "CFG", dataclasses.replace(cache.CFG, base_url=url))
    st.cache_data.clear()
    return request.param


def run_page(page: str, mode: str) -> AppTest:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    at.session_state["mode_choice"] = MODES[mode]
    at.run()
    if page != PAGES[0]:
        at.switch_page(page)
        at.run()
    return at


def all_text(at: AppTest) -> str:
    parts = [e.value for e in at.markdown] + [e.value for e in at.warning]
    parts += (
        [e.value for e in at.error] + [e.value for e in at.info] + [e.value for e in at.caption]
    )
    return "\n".join(str(p) for p in parts)


@pytest.mark.parametrize("mode", ["books", "simulated"])
@pytest.mark.parametrize("page", PAGES)
def test_page_renders(page: str, mode: str, source: str) -> None:
    at = run_page(page, mode)
    assert not at.exception, at.exception
    text = all_text(at)
    assert (SIM_TEXT in text) == (mode == "simulated")  # simulated is always labelled
    if source == "offline":
        assert "live data unavailable" in text
    else:
        assert "Live data unavailable" not in text


# ---------- specific behaviours ----------


def test_switch_button_moves_to_simulated(source: str) -> None:
    at = run_page(PAGES[0], "books")
    buttons = [b for b in at.button if b.label == "Switch to simulated demo"]
    assert buttons, "real mode should offer the demo when nothing changed"
    buttons[0].click()
    at.run()
    assert not at.exception
    assert SIM_TEXT in all_text(at)


def test_movement_slider_is_clamped(source: str) -> None:
    at = run_page("app_pages/movement.py", "simulated")
    assert "days of history available" in all_text(at)  # default 7 > 5 days of sim history


def test_fallback_texts(source: str) -> None:
    if source != "offline":
        pytest.skip("fallback only")
    at = run_page("app_pages/quality.py", "books")
    text = all_text(at)
    assert "Showing bundled snapshot from" in text
    assert "describes the full 300-row run, not the 50-row snapshot" in text
    assert "last scraped" not in text  # never implies live data


def test_simulated_quality_shows_fail_run(source: str) -> None:
    at = run_page("app_pages/quality.py", "simulated")
    assert "From the simulated run log" in all_text(at)
    frames = [df.value for df in at.dataframe]
    run_table = next(f for f in frames if "error_message" in f.columns)
    assert (run_table["status"] == "FAIL").any()
    assert run_table["error_message"].str.startswith("[SIMULATED]").any()
    assert any("Failed run" in e.value and "[SIMULATED]" in e.value for e in at.error)
