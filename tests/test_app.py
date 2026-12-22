"""Smoke test: every page renders in every mode, live and offline, without exceptions.

"Live" is served from the bundled snapshot via a file:// base URL, so tests never touch the
network and stay deterministic.
"""

from __future__ import annotations

import dataclasses
import shutil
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
    "app_pages/map.py",  # fuel only
]
FUEL_ONLY = {"app_pages/map.py"}
MODES = {
    "fuel": "Fuel prices – France (real, daily)",
    "books": "Books (sandbox)",
    "simulated": "Simulated demo",
}
SIM_TEXT = "SIMULATED DATA"
ATTRIBUTION = "Licence Ouverte"


@pytest.fixture(params=["live", "offline"])
def source(request, monkeypatch) -> str:
    # Offline: nothing listens on port 9, so every download fails.
    live = (ROOT / "fallback_data").as_uri()
    url = live if request.param == "live" else "http://127.0.0.1:9"
    import dashboard.cache as cache

    monkeypatch.setattr(cache, "CFG", dataclasses.replace(cache.CFG, base_url=url))
    st.cache_data.clear()
    return request.param


def run_page(page: str, mode: str | None) -> AppTest:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    if mode is not None:  # None: first visit, no choice made yet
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


@pytest.mark.parametrize("mode", ["fuel", "books", "simulated"])
@pytest.mark.parametrize("page", PAGES)
def test_page_renders(page: str, mode: str, source: str) -> None:
    if page in FUEL_ONLY and mode != "fuel":
        pytest.skip("fuel-only page")
    at = run_page(page, mode)
    assert not at.exception, at.exception
    text = all_text(at)
    assert (SIM_TEXT in text) == (mode == "simulated")  # simulated is always labelled
    assert (ATTRIBUTION in text) == (mode == "fuel")  # licence attribution on every fuel page
    assert "station name" not in text.lower()  # labels are derived, never station names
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


# ---------- fuel ----------


def test_fuel_is_the_default_mode(source: str) -> None:
    at = run_page(PAGES[0], None)
    assert not at.exception
    labels = [m.label for m in at.metric]
    assert "Median Gazole price" in labels
    assert not any("average" in lbl.lower() for lbl in labels)  # no cross-fuel average
    assert ATTRIBUTION in all_text(at)
    assert "Publisher's file last updated 2026-12-06 23:27 UTC" in all_text(at)


def test_fuel_outages_are_split_at_30_days(source: str) -> None:
    at = run_page("app_pages/stock.py", "fuel")
    labels = [m.label for m in at.metric]
    assert "Ongoing, started in the last 30 days" in labels
    assert "Ongoing, older than 30 days" in labels
    assert "doesn't say why" in all_text(at)


def test_fuel_fallback_texts(source: str) -> None:
    if source != "offline":
        pytest.skip("fallback only")
    at = run_page("app_pages/quality.py", "fuel")
    text = all_text(at)
    assert "Showing bundled snapshot from" in text
    assert "rows of the 5 departments shown, not the" in text
    assert "(official daily file), downloaded" not in text  # never implies a live download


def test_no_page_source_says_station_name() -> None:
    for path in [*ROOT.glob("app_pages/*.py"), *ROOT.glob("dashboard/*.py"), ROOT / "app.py"]:
        assert "station name" not in path.read_text(encoding="utf-8").lower(), path


def serve_snapshot_with_run_log_rows(tmp_path: Path, monkeypatch, rows: list[dict]) -> None:
    """Serve a copy of the snapshot as the live source, with rows appended to the fuel run
    log (the way sample 1 appends them: the log is never rewritten)."""
    shutil.copytree(ROOT / "fallback_data", tmp_path / "src")
    log = tmp_path / "src" / "reports" / "fuel" / "run_log.csv"
    text = log.read_text(encoding="utf-8-sig").rstrip("\n")
    columns = text.splitlines()[0].split(",")
    lines = []
    for extra in rows:
        row = dict.fromkeys(columns, "") | extra
        lines.append(",".join(row[c] for c in columns))
    log.write_text(text + "\n" + "\n".join(lines) + "\n", encoding="utf-8-sig")
    import dashboard.cache as cache

    url = (tmp_path / "src").as_uri()
    monkeypatch.setattr(cache, "CFG", dataclasses.replace(cache.CFG, base_url=url))
    st.cache_data.clear()


@pytest.fixture
def skipped_day_source(tmp_path, monkeypatch) -> Path:
    """The snapshot plus one SKIPPED day in the fuel run log, served as the live source."""
    serve_snapshot_with_run_log_rows(
        tmp_path,
        monkeypatch,
        [
            {
                "run_date": "2026-12-07",
                "status": "SKIPPED",
                "failed_checks": "source_published",
                "error_message": "file for 2026-12-07 not published yet",
            }
        ],
    )
    return tmp_path


def test_fuel_quality_shows_skipped_day(skipped_day_source: Path) -> None:
    at = run_page("app_pages/quality.py", "fuel")
    assert not at.exception
    warnings = [w.value for w in at.warning]
    assert any("Skipped day 2026-12-07" in w and "not published yet" in w for w in warnings)
    assert "1 skipped" in all_text(at)
    run_table = next(df.value for df in at.dataframe if "error_message" in df.value.columns)
    assert (run_table["status"] == "SKIPPED").sum() == 1


def serve_snapshot_with_manifest(tmp_path: Path, monkeypatch, body: bytes | None) -> None:
    """Serve a copy of the snapshot as the live source, with `body` as the fuel manifest."""
    src = tmp_path / "src"
    shutil.copytree(ROOT / "fallback_data", src)
    if body is not None:
        (src / "data" / "fuel" / "history" / "index.json").write_bytes(body)
    import dashboard.cache as cache

    monkeypatch.setattr(cache, "CFG", dataclasses.replace(cache.CFG, base_url=src.as_uri()))
    st.cache_data.clear()


def test_fuel_history_follows_a_valid_manifest(tmp_path, monkeypatch) -> None:
    from tests.fuel_fixtures import manifest_bytes

    days = ["2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05", "2026-12-06"]
    serve_snapshot_with_manifest(tmp_path, monkeypatch, manifest_bytes(days))
    at = run_page(PAGES[0], "fuel")
    assert not at.exception
    text = all_text(at)
    assert "5 daily file(s) loaded" in text  # only the listed days, not the run log's 31
    assert "come from the run log" not in text


@pytest.mark.parametrize(
    "body", [b"{not json", b'{"version": 1, "files": [{"run_date": "2026-12-06"}]}']
)
def test_invalid_manifest_never_breaks_a_page(tmp_path, monkeypatch, body: bytes) -> None:
    serve_snapshot_with_manifest(tmp_path, monkeypatch, body)
    for page in PAGES:
        at = run_page(page, "fuel")
        assert not at.exception, (page, at.exception)
        text = all_text(at)
        assert "come from the run log" in text  # the note says what happened
        assert "Live data unavailable" not in text  # still live, not the snapshot banner
    at = run_page(PAGES[0], "fuel")
    assert "31 daily file(s) loaded" in all_text(at)  # run-log PASS days were used


def test_retried_day_is_resolved_and_unretried_day_still_warns(tmp_path, monkeypatch) -> None:
    skip = {"status": "SKIPPED", "failed_checks": "source_fresh"}
    serve_snapshot_with_run_log_rows(
        tmp_path,
        monkeypatch,
        [
            skip | {"run_date": "2026-12-07", "started_at": "2026-12-08T15:07:41Z",
                    "error_message": "source_fresh: 4.4% of prices updated on 2026-12-07"},
            {"run_date": "2026-12-07", "status": "PASS", "rows_clean": "36000",
             "started_at": "2026-12-09T07:18:20Z"},
            skip | {"run_date": "2026-12-08", "started_at": "2026-12-09T07:20:00Z",
                    "error_message": "source_fresh: 3.1% of prices updated on 2026-12-08"},
        ],
    )  # fmt: skip
    at = run_page("app_pages/quality.py", "fuel")
    assert not at.exception

    # Resolved: a green callout, the original message only inside an expander.
    successes = [s.value for s in at.success]
    assert any(
        "2026-12-07: skipped on first try (source_fresh), re-processed and passed on 2026-12-09."
        in s
        for s in successes
    )
    assert "Original message (2026-12-07, SKIPPED)" in [e.label for e in at.expander]
    warnings = [w.value for w in at.warning]
    assert not any("2026-12-07" in w for w in warnings)  # not shown as the current state

    # Unresolved: the yellow callout is unchanged.
    assert any("Skipped day 2026-12-08" in w for w in warnings)
    assert "re-processed and passed later" in all_text(at)

    # The log itself is shown as written, with the resolution next to the old row.
    table = next(df.value for df in at.dataframe if "error_message" in df.value.columns)
    assert (table["status"] == "SKIPPED").sum() == 2
    assert table.loc[table["status"] == "SKIPPED", "resolved_on"].tolist() == ["", "2026-12-09"]
