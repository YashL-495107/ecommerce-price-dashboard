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
    manifest_bytes,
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


def test_parse_manifest_reads_sample_1_spec() -> None:
    # The example from sample 1's README (fuel output contract), shortened to two files.
    data = manifest_bytes(["2026-11-06", "2026-12-05"], rows=[4361, 4397])
    assert fuel.parse_manifest(data, "data/fuel/history/") == [
        ("2026-11-06", "data/fuel/history/2026-11-06.parquet"),
        ("2026-12-05", "data/fuel/history/2026-12-05.parquet"),
    ]


def test_parse_manifest_accepts_an_empty_history() -> None:
    assert fuel.parse_manifest(manifest_bytes([]), "h") == []


def _manifest(**changes: object) -> dict:
    obj = json.loads(manifest_bytes(["2026-12-04", "2026-12-05"], rows=[10, 20]))
    obj.update(changes)
    return obj


def _entry(**changes: object) -> dict:
    return {"date": "2026-12-04", "file": "2026-12-04.parquet", "rows": 10, "bytes": 1} | changes


BAD_MANIFESTS = {
    "not JSON": b"<html>Not Found</html>",
    "a list": json.dumps([_entry()]).encode(),
    "unknown version": json.dumps(_manifest(version=2)).encode(),
    "no version": json.dumps({k: v for k, v in _manifest().items() if k != "version"}).encode(),
    "files not a list": json.dumps(_manifest(files="2026-12-04.parquet")).encode(),
    "old keys run_date/path": json.dumps(
        _manifest(files=[{"run_date": "2026-12-04", "path": "2026-12-04.parquet", "rows": 10}])
    ).encode(),
    "impossible date": json.dumps(_manifest(files=[_entry(date="2026-02-30")])).encode(),
    "file outside the folder": json.dumps(
        _manifest(files=[_entry(file="../latest.parquet")])
    ).encode(),
    "not parquet": json.dumps(_manifest(files=[_entry(file="2026-12-04.csv")])).encode(),
    "rows not a number": json.dumps(_manifest(files=[_entry(rows="10")])).encode(),
    "count disagrees": json.dumps(_manifest(count=3)).encode(),
    "total_rows disagrees": json.dumps(_manifest(total_rows=999)).encode(),
    "last_date disagrees": json.dumps(_manifest(last_date="2026-12-06")).encode(),
    "duplicate date": json.dumps(
        _manifest(files=[_entry(), _entry()], count=2, total_rows=20, last_date="2026-12-04")
    ).encode(),
    "not oldest first": json.dumps(
        _manifest(
            files=[_entry(date="2026-12-05", file="2026-12-05.parquet", rows=20), _entry()],
            first_date="2026-12-05",
            last_date="2026-12-04",
        )
    ).encode(),
}


@pytest.mark.parametrize("case", list(BAD_MANIFESTS))
def test_parse_manifest_rejects_anything_off_spec(case: str) -> None:
    with pytest.raises(fuel.ManifestError):
        fuel.parse_manifest(BAD_MANIFESTS[case], "h")


@pytest.mark.parametrize("case", list(BAD_MANIFESTS))
def test_invalid_manifest_falls_back_to_run_log_with_a_note(paths, case: str) -> None:
    log = fuel_run_log()
    log["run_date"] = pd.to_datetime(log["run_date"])
    files = {paths["history_manifest"]: BAD_MANIFESTS[case]}
    plan, notes = fuel.plan_history(
        getter(files), paths["history_dir"], paths["history_manifest"], log,
        pd.Timestamp("2026-12-06"), 31,
    )  # fmt: skip
    assert plan.source == "run_log"
    assert [d for d, _ in plan.files] == ["2026-12-04", "2026-12-06"]
    assert len(notes) == 1 and "come from the run log" in notes[0]


def test_invalid_manifest_still_loads_the_whole_bundle(cfg, paths) -> None:
    files = fuel_files(paths, **{paths["history_manifest"]: BAD_MANIFESTS["count disagrees"]})
    bundle = load_bundle("fuel", cfg, getter(files), failing)
    assert bundle.source == "live" and bundle.history_source == "run_log"
    assert bundle.history["run_date"].nunique() == 2
    assert any("doesn't match the expected format" in n for n in bundle.notes)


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
    manifest = manifest_bytes(["2026-12-04", "2026-12-05", "2026-12-06"])
    files = {paths["history_manifest"]: manifest}
    log = fuel_run_log()
    log["run_date"] = pd.to_datetime(log["run_date"])
    plan, notes = fuel.plan_history(
        getter(files), paths["history_dir"], paths["history_manifest"], log,
        pd.Timestamp("2026-12-06"), 2,
    )  # fmt: skip
    assert plan.source == "manifest" and notes == []
    # 12-05 is SKIPPED in the run log, but the manifest lists only files that exist.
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


# ---------- step 3: fuel views ----------


def _views_latest() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "product_id": ["1-Gazole", "2-Gazole", "1-E85", "3-SP98", "3-Gazole", "4-Gazole"],
            "station_id": ["1", "2", "1", "3", "3", "4"],
            "title": ["g1", "g2", "e1", "s3", "g3", "g4"],
            "category": ["Gazole", "Gazole", "E85", "SP98", "Gazole", "Gazole"],
            "department": ["Nord", "Nord", "Nord", "Gironde", "Gironde", "Gironde"],
            "price": [1.70, 1.80, 0.86, 2.00, None, None],
            "stock_status": ["IN_STOCK"] * 4 + ["OUT_OF_STOCK"] * 2,
            "shortage_since": pd.to_datetime(
                [None, None, None, None, "2026-12-01T08:00:00Z", "2025-01-01T08:00:00Z"],
                utc=True,
            ),
            "run_date": pd.Timestamp("2026-12-06"),
            "anomaly_flags": [""] * 6,
        }
    )


def test_fuel_kpis_use_median_gazole_never_a_cross_fuel_average() -> None:
    from dashboard.fuel_views import compute_fuel_kpis

    changes = pd.DataFrame({"change_type": ["PRICE_CHANGE", "OUT_OF_STOCK"]})
    k = compute_fuel_kpis(_views_latest(), changes, {"status": "SKIPPED"})
    assert k.median_headline == pytest.approx(1.75)  # Gazole only; E85 and SP98 ignored
    assert (k.prices_tracked, k.stations, k.departments) == (6, 4, 2)
    assert k.pct_available == pytest.approx(4 / 6 * 100)
    assert k.price_changes == 1 and k.status == "SKIPPED"


def test_median_per_fuel_in_fixed_order() -> None:
    from dashboard.fuel_views import median_per_fuel

    out = median_per_fuel(_views_latest())
    assert out["category"].tolist() == ["Gazole", "SP98", "E85"]
    assert out["prices"].tolist() == [2, 1, 1]


def test_ongoing_outages_split_at_30_days() -> None:
    from dashboard.fuel_views import BUCKET_OLDER, BUCKET_RECENT, ongoing_outages

    out = ongoing_outages(_views_latest())
    assert out["title"].tolist() == ["g3", "g4"]
    assert out["days_out"].tolist()[0] == 5
    assert out["bucket"].tolist() == [BUCKET_RECENT, BUCKET_OLDER]


def test_attribution_formats_publisher_date() -> None:
    from dashboard.fuel_views import attribution, attribution_markdown

    a = attribution(
        {
            "source": {
                "name": "Prix des carburants",
                "page": "https://example.org/p",
                "licence": "Licence Ouverte",
                "licence_url": "https://example.org/l",
                "last_modified": "Sun, 06 Dec 2026 23:27:08 GMT",
            }
        }
    )
    assert a is not None and a.last_modified == "2026-12-06 23:27 UTC"
    assert "Licence Ouverte" in attribution_markdown(a)


def test_fuel_null_reasons_and_skipped_messages_kept() -> None:
    from dashboard import quality

    rates = quality.null_rate_frame({"null_rate": {"brand": 1.0, "price": 0.1, "city": 0}}, "fuel")
    assert rates.set_index("field")["expected_empty"].to_dict() == {
        "brand": True,
        "price": True,
        "city": False,
    }
    log = pd.DataFrame(
        {
            "run_date": pd.to_datetime(["2026-12-05", "2026-12-06"]),
            "status": ["SKIPPED", "PASS"],
            "rows_clean": [0, 36000],
            "started_at": ["2026-12-06T16:00:00Z", "2026-12-06T16:00:05Z"],
            "error_message": ["file not published", "ignored"],
        }
    )
    runs = quality.run_history({}, pd.DataFrame(), log, mode="fuel", kind="fuel").runs
    assert runs["run_label"].tolist() == ["2026-12-05", "2026-12-06"]  # by file day
    assert runs["error_message"].tolist() == ["file not published", ""]


# ---------- step 4: station map ----------


def test_map_points_bins_prices_and_skips_out_of_stock() -> None:
    from dashboard.fuel_views import map_points

    latest = pd.DataFrame(
        {
            "title": [f"Gazole · 59000 Lille · #{i}" for i in range(7)],
            "category": ["Gazole"] * 6 + ["E85"],
            "department": ["Nord"] * 7,
            "price": [1.6, 1.7, 1.8, 1.9, 2.0, None, 0.9],
            "stock_status": ["IN_STOCK"] * 5 + ["OUT_OF_STOCK", "IN_STOCK"],
            "latitude": [50.6, 50.7, 50.5, 50.6, 50.4, 50.6, 50.6],
            "longitude": [3.0, 3.1, 3.2, 3.0, 2.9, 3.0, 3.0],
            "price_updated_at": pd.to_datetime(["2026-12-05T10:00:00Z"] * 7, utc=True),
        }
    )
    data = map_points(latest, "Gazole")
    assert len(data.points) == 5 and data.out_of_stock == 1 and data.no_coordinates == 0
    assert len(data.legend) == 5
    assert data.legend[0][1] == "€1.600 · 1"
    assert data.points["price_text"].iloc[0] == "€1.600/L"
    # Cheapest is the lightest shade, dearest the darkest.
    by_price = data.points.sort_values("price")["color"].tolist()
    assert by_price[0] != by_price[-1] and sum(by_price[0]) > sum(by_price[-1])


def test_fit_view_keeps_far_points_in_view() -> None:
    from dashboard.fuel_views import fit_view

    pts = pd.DataFrame({"latitude": [42.8, 43.3, 43.4, 51.06], "longitude": [-1.2, 5.4, 5.3, 4.1]})
    v = fit_view(pts)
    assert 42.8 < v["latitude"] < 51.06 and v["latitude"] == pytest.approx(46.93)
    assert 4 <= v["zoom"] <= 6
