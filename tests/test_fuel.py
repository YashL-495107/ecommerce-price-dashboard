import json
from collections.abc import Callable

import pandas as pd
import pytest

from dashboard import fuel
from dashboard.contract import ContractError
from dashboard.fetch import FetchError
from dashboard.loaders import load_bundle
from tests.fuel_fixtures import (
    csv_bytes,
    fuel_files,
    fuel_history_day,
    fuel_latest,
    fuel_report,
    fuel_run_log,
)


def getter(files: dict[str, bytes]) -> Callable[[str], bytes]:
    def get(path: str) -> bytes:
        if path not in files:
            raise FetchError(path, "HTTP 404", status=404)
        return files[path]

    return get


def failing(path: str) -> bytes:
    raise FetchError(path, "network error: timed out")


@pytest.fixture
def paths(cfg) -> dict[str, str]:
    return cfg.files["fuel"]


# ---------- parsing and contract ----------


def test_latest_keeps_leading_zeros_and_types() -> None:
    df = fuel.parse_latest("latest.csv", csv_bytes(fuel_latest()))
    assert df.loc[0, "department_code"] == "01"
    assert df.loc[0, "postcode"] == "01000"
    assert str(df["run_date"].dtype) == "datetime64[ns]"
    assert df["price"].isna().sum() == 1  # out-of-stock row keeps an empty price
    assert df["brand"].isna().all()  # never published, never filled


def test_latest_contract_names_missing_columns() -> None:
    broken = fuel_latest().drop(columns=["latitude", "station_id"])
    with pytest.raises(ContractError) as info:
        fuel.parse_latest("latest.csv", csv_bytes(broken))
    assert info.value.missing == ["station_id", "latitude"]


def test_report_requires_attribution() -> None:
    report = fuel_report()
    del report["source"]["last_modified"]
    with pytest.raises(ContractError) as info:
        fuel.parse_report("latest.json", json.dumps(report).encode())
    assert info.value.missing == ["source.last_modified"]
    no_source = fuel_report()
    del no_source["source"]
    with pytest.raises(ContractError):
        fuel.parse_report("latest.json", json.dumps(no_source).encode())


def test_history_label_from_latest_or_derived() -> None:
    latest = fuel.normalize_latest(fuel_latest())
    day = fuel_history_day("2026-12-05")
    removed = day.iloc[[0]].assign(product_id="999-SP98", station_id="999", category="SP98")
    hist = fuel.normalize_history(pd.concat([day, removed]), latest)
    assert hist.loc[hist["product_id"] == "1000001-Gazole", "title"].iloc[0] == (
        "Gazole · 01000 Bourg-en-Bresse · #1000001"
    )
    assert hist.loc[hist["product_id"] == "999-SP98", "title"].iloc[0] == (
        "SP98 · 01000 Bourg-en-Bresse · #999"
    )


# ---------- history discovery ----------


def test_parse_manifest_formats() -> None:
    full = {"files": [{"run_date": "2026-12-06", "path": "2026-12-06.parquet", "rows": 4}]}
    assert fuel.parse_manifest(json.dumps(full).encode(), "data/fuel/history") == [
        ("2026-12-06", "data/fuel/history/2026-12-06.parquet")
    ]
    bare = ["2026-12-05.parquet", "2026-12-04"]
    assert [d for d, _ in fuel.parse_manifest(json.dumps(bare).encode(), "h")] == [
        "2026-12-04", "2026-12-05",
    ]  # fmt: skip


def test_plan_uses_run_log_pass_days_until_manifest_exists(paths) -> None:
    log = fuel_run_log()
    log["run_date"] = pd.to_datetime(log["run_date"])
    plan, notes = fuel.plan_history(
        getter({}), paths["history_dir"], paths["history_manifest"], log,
        pd.Timestamp("2026-12-06"), 31,
    )  # fmt: skip
    assert plan.source == "run_log" and notes == []
    assert [d for d, _ in plan.files] == ["2026-12-04", "2026-12-06"]  # SKIPPED/FAIL excluded


def test_plan_prefers_manifest_and_caps_days(paths) -> None:
    manifest = {"files": [{"run_date": d} for d in ["2026-12-04", "2026-12-05", "2026-12-06"]]}
    files = {paths["history_manifest"]: json.dumps(manifest).encode()}
    plan, _ = fuel.plan_history(
        getter(files), paths["history_dir"], paths["history_manifest"], None,
        pd.Timestamp("2026-12-06"), 2,
    )  # fmt: skip
    assert plan.source == "manifest"
    assert [d for d, _ in plan.files] == ["2026-12-05", "2026-12-06"]


def test_missing_history_day_is_a_note_not_a_failure(paths) -> None:
    latest = fuel.normalize_latest(fuel_latest())
    plan = fuel.HistoryPlan(
        [("2026-12-05", f"{paths['history_dir']}/2026-12-05.parquet"),
         ("2026-12-06", f"{paths['history_dir']}/2026-12-06.parquet")], "run_log",
    )  # fmt: skip
    files = fuel_files(paths)
    history, notes = fuel.load_history(plan, getter(files), latest)
    assert history["run_date"].nunique() == 1
    assert notes and "2026-12-05" in notes[0]


# ---------- whole bundle ----------


def test_fuel_bundle_live(cfg, paths) -> None:
    bundle = load_bundle("fuel", cfg, getter(fuel_files(paths)), failing)
    assert (bundle.kind, bundle.source, bundle.history_source) == ("fuel", "live", "run_log")
    assert bundle.problems == [] and bundle.notes == []
    assert bundle.history["run_date"].nunique() == 2
    assert bundle.run_log is not None and "SKIPPED" in set(bundle.run_log["status"])
    assert bundle.report["source"]["last_modified"].startswith("Sun, 06 Dec 2026")


def test_fuel_contract_break_falls_back_whole_mode(cfg, paths) -> None:
    broken = fuel_report()
    del broken["source"]
    live = fuel_files(paths, report=json.dumps(broken).encode())
    snapshot = fuel_files(paths)
    snapshot.pop(f"{paths['history_dir']}/2026-12-04.parquet")  # snapshot has one day only
    bundle = load_bundle("fuel", cfg, getter(live), getter(snapshot))
    assert bundle.source == "fallback"
    assert any("Missing: source" in p for p in bundle.problems)
    # History came from the snapshot too (one day), never from live (two days).
    assert bundle.history["run_date"].nunique() == 1


# ---------- step 2: formatting, freshness, filters for fuel ----------


def test_fuel_formatting_uses_three_and_two_decimals() -> None:
    from dashboard.formatting import fmt_money, fmt_pct

    assert fmt_money(1.6789, "€", 3) == "€1.679"
    assert fmt_pct(0.0123, decimals=2) == "0.01%"
    assert fmt_pct(-1.234, signed=True, decimals=2) == "-1.23%"


def _fuel_latest_for(day: str) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "run_date": [pd.Timestamp(day)],
            "scraped_at": [pd.Timestamp(day, tz="UTC") + pd.Timedelta(hours=30)],
        }
    )


def test_fuel_freshness_text_and_two_day_rule() -> None:
    from dashboard.freshness import describe_freshness

    latest = _fuel_latest_for("2026-12-06")
    now = pd.Timestamp("2026-12-07T08:00:00Z")
    f = describe_freshness(latest, now, "fuel", "live", stale_after_days=2, kind="fuel")
    assert f.text == "Prices for 2026-12-06 (official daily file), downloaded 2 hours ago"
    assert not f.is_stale
    # Two days behind is still normal; three days is not.
    two = describe_freshness(
        latest, now + pd.Timedelta(days=1), "fuel", "live", stale_after_days=2, kind="fuel"
    )
    assert not two.is_stale
    three = describe_freshness(
        latest, now + pd.Timedelta(days=2), "fuel", "live", stale_after_days=2, kind="fuel"
    )
    assert three.is_stale and "2026-12-06, 3 days ago" in three.stale_message


def test_fuel_freshness_fallback_never_stale() -> None:
    from dashboard.freshness import describe_freshness

    latest = _fuel_latest_for("2026-12-06")
    later = pd.Timestamp("2027-01-30T08:00:00Z")
    f = describe_freshness(latest, later, "fuel", "fallback", stale_after_days=2, kind="fuel")
    assert not f.is_stale and f.text.startswith("Showing bundled snapshot from 2026-12-06")


def test_department_filter_and_cent_price_range() -> None:
    from dashboard.filters import Filters, apply_filters, filter_options

    latest = pd.DataFrame(
        {
            "product_id": ["a", "b", "c"],
            "category": ["Gazole", "Gazole", "E85"],
            "department": ["Nord", "Gironde", "Nord"],
            "price": [1.654, 1.701, 0.859],
            "stock_status": ["IN_STOCK"] * 3,
        }
    )
    opts = filter_options(latest, step=0.01)
    assert opts.departments == ["Gironde", "Nord"]
    assert (opts.price_floor, opts.price_ceil) == (0.85, 1.71)
    out = apply_filters(latest, Filters(departments=("Nord",)))
    assert out["product_id"].tolist() == ["a", "c"]
