from collections.abc import Callable

import pandas as pd
import pytest

from dashboard.fetch import FetchError
from dashboard.loaders import (
    DataUnavailableError,
    load_bundle,
    normalize_products,
    read_csv_bytes,
)
from tests.conftest import csv_bytes, file_map, make_history


def getter(files: dict[str, bytes]) -> Callable[[str], bytes]:
    def get(path: str) -> bytes:
        if path not in files:
            raise FetchError(path, "HTTP 404", status=404)
        return files[path]

    return get


def failing(path: str) -> bytes:
    raise FetchError(path, "network error: timed out")


def test_bom_is_stripped() -> None:
    df = read_csv_bytes("product_id,price\nA,1.5\n".encode("utf-8-sig"))
    assert list(df.columns) == ["product_id", "price"]


def test_normalize_products_types() -> None:
    raw = make_history()
    raw["price"] = raw["price"].astype(object)
    raw.loc[0, "price"] = "not a number"
    raw["is_simulated"] = ["False", "True"] + [False] * (len(raw) - 2)
    df = normalize_products(raw)
    assert pd.isna(df.loc[0, "price"])  # bad value -> NaN, never guessed
    assert df["is_simulated"].tolist()[:2] == [False, True]
    assert str(df["run_date"].dtype) == "datetime64[ns]"
    assert df["brand"].isna().all()  # empty stays empty


def test_live_load(cfg) -> None:
    paths = cfg.files["books"]
    bundle = load_bundle("books", cfg, getter(file_map(paths)), failing)
    assert bundle.source == "live"
    assert bundle.problems == []
    assert len(bundle.latest) == 3
    assert bundle.run_log is None  # 404 is normal for the optional run log
    assert bundle.notes == []


def test_any_failure_switches_whole_mode_to_fallback(cfg) -> None:
    paths = cfg.files["books"]
    live = file_map(paths)
    del live[paths["history"]]
    bundle = load_bundle("books", cfg, getter(live), getter(file_map(paths)))
    assert bundle.source == "fallback"
    assert any("history.parquet" in p for p in bundle.problems)


def test_contract_break_names_missing_columns(cfg) -> None:
    paths = cfg.files["books"]
    broken = make_history().drop(columns=["price", "title"])
    live = file_map(paths, latest=csv_bytes(broken))
    bundle = load_bundle("books", cfg, getter(live), getter(file_map(paths)))
    assert bundle.source == "fallback"
    assert any("Missing: title, price" in p for p in bundle.problems)


def test_both_sources_fail_raises_with_reasons(cfg) -> None:
    with pytest.raises(DataUnavailableError) as info:
        load_bundle("books", cfg, failing, failing)
    assert len(info.value.problems) == 8  # 4 files x (live + fallback)


def test_run_log_used_when_present(cfg) -> None:
    paths = cfg.files["books"]
    log = pd.DataFrame(
        {"run_date": ["2026-12-02", "2026-12-01"], "status": ["fail", "PASS"], "rows": [0, 3]}
    )
    files = file_map(paths)
    files[paths["run_log"]] = csv_bytes(log)
    bundle = load_bundle("books", cfg, getter(files), failing)
    assert bundle.run_log is not None
    assert bundle.run_log["status"].tolist() == ["PASS", "FAIL"]  # sorted, upper-cased


def test_run_log_without_required_columns_is_ignored(cfg) -> None:
    paths = cfg.files["books"]
    files = file_map(paths)
    files[paths["run_log"]] = csv_bytes(pd.DataFrame({"date": ["2026-12-01"]}))
    bundle = load_bundle("books", cfg, getter(files), failing)
    assert bundle.run_log is None
    assert any("missing run_date, status" in n for n in bundle.notes)


def test_simulated_rows_in_real_feed_are_reported(cfg) -> None:
    paths = cfg.files["books"]
    hist = make_history()
    latest = hist[hist["run_date"] == "2026-12-03"].copy()
    latest["is_simulated"] = True
    bundle = load_bundle("books", cfg, getter(file_map(paths, latest=csv_bytes(latest))), failing)
    assert any("marked is_simulated=true" in n for n in bundle.notes)


def test_run_log_comes_from_fallback_when_falling_back(cfg) -> None:
    paths = cfg.files["books"]
    log = pd.DataFrame({"run_date": ["2026-12-01"], "status": ["PASS"]})
    snapshot = file_map(paths)
    snapshot[paths["run_log"]] = csv_bytes(log)
    bundle = load_bundle("books", cfg, failing, getter(snapshot))
    assert bundle.source == "fallback"
    assert bundle.run_log is not None and len(bundle.run_log) == 1
