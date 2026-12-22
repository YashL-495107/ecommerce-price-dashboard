import math
from datetime import timedelta

import pandas as pd

from dashboard import transforms as t
from dashboard.filters import Filters, apply_filters, filter_by_products, filter_options
from dashboard.formatting import fmt_money, fmt_pct, relative_time
from dashboard.freshness import describe_freshness

NOW = pd.Timestamp("2026-12-03T10:00:00Z")


# ---------- filters ----------


def test_filter_options(latest: pd.DataFrame) -> None:
    opts = filter_options(latest)
    assert opts.categories == ["Default", "Poetry", "Travel"]
    assert (opts.price_floor, opts.price_ceil) == (9.0, 30.0)


def test_apply_filters(latest: pd.DataFrame) -> None:
    assert len(apply_filters(latest, Filters())) == 3
    assert apply_filters(latest, Filters(categories=("Poetry",)))["product_id"].tolist() == ["A"]
    assert len(apply_filters(latest, Filters(price_min=15, price_max=25))) == 1
    assert len(apply_filters(latest, Filters(statuses=("LOW_STOCK", "OUT_OF_STOCK")))) == 2


def test_filter_by_products(history: pd.DataFrame) -> None:
    assert set(filter_by_products(history, ["A"])["run_date"].dt.day) == {1, 2, 3}


# ---------- KPIs ----------


def test_kpis(latest, changes, report) -> None:
    k = t.compute_kpis(latest, changes, report)
    assert k.products == 3
    assert math.isclose(k.avg_price, (9 + 20 + 30) / 3)
    assert math.isclose(k.pct_in_stock, 2 / 3 * 100)  # LOW_STOCK counts as in stock
    assert k.price_changes == 1
    assert k.anomalies == 1
    assert k.status == "PASS"


def test_kpis_on_empty_selection(latest, changes, report) -> None:
    k = t.compute_kpis(latest.iloc[0:0], changes.iloc[0:0], report)
    assert k.products == 0 and math.isnan(k.avg_price) and math.isnan(k.pct_in_stock)


def test_products_per_run(history) -> None:
    assert t.products_per_run(history)["products"].tolist() == [2, 3, 3]


# ---------- price movement ----------


def test_history_span_and_clamp(history) -> None:
    assert t.history_span_days(history) == 2
    assert t.clamp_days(7, 2) == (2, True)
    assert t.clamp_days(1, 2) == (1, False)


def test_movers_one_day(history) -> None:
    movers = t.price_movers(history, 1)
    assert movers["product_id"].tolist() == ["A"]  # 12 -> 9; B is flat; C is flat
    row = movers.iloc[0]
    assert (row["old_price"], row["new_price"]) == (12.0, 9.0)
    assert math.isclose(row["pct_change"], -25.0)


def test_movers_two_days_skips_products_missing_at_start(history) -> None:
    movers = t.price_movers(history, 2)
    assert movers["product_id"].tolist() == ["A"]  # 10 -> 9; C didn't exist on day 1
    assert math.isclose(movers.iloc[0]["pct_change"], -10.0)


def test_movers_empty_cases(history) -> None:
    assert t.price_movers(history, 0).empty
    single_run = history[history["run_date"] == history["run_date"].max()]
    assert t.price_movers(single_run, 3).empty


def test_drops_and_rises(history) -> None:
    movers = t.price_movers(history, 1)
    assert len(t.biggest_drops(movers)) == 1
    assert t.biggest_rises(movers).empty


def test_price_history_and_labels(history) -> None:
    ph = t.price_history(history, "A")
    assert ph["price"].tolist() == [10.0, 12.0, 9.0]
    dup = history.assign(title="Same")
    labels = t.product_labels(dup)
    assert labels == {"Same (A)": "A", "Same (B)": "B", "Same (C)": "C"}


# ---------- stock and categories ----------


def test_stock_events_and_low_stock(changes, latest) -> None:
    went_out, came_back = t.stock_events(changes)
    assert went_out["product_id"].tolist() == ["B"]
    assert came_back.empty
    assert t.low_stock(latest)["product_id"].tolist() == ["C"]


def test_category_stats(latest) -> None:
    stats = t.category_stats(latest).set_index("category")
    assert stats.loc["Default", "products"] == 1
    assert stats.loc["Default", "pct_in_stock"] == 0.0
    assert stats.loc["Travel", "pct_in_stock"] == 100.0
    assert stats.loc["Default", "avg_rating"] == 5.0


# ---------- formatting and freshness ----------


def test_formatting() -> None:
    assert fmt_money(51.771) == "£51.77"
    assert fmt_money(-2.5) == "-£2.50"
    assert fmt_money(float("nan")) == "–"
    assert fmt_pct(12.345) == "12.3%"
    assert fmt_pct(-3.21, signed=True) == "-3.2%"
    assert relative_time(timedelta(minutes=5)) == "5 minutes ago"
    assert relative_time(timedelta(hours=1)) == "1 hour ago"
    assert relative_time(timedelta(days=3)) == "3 days ago"
    assert relative_time(timedelta(seconds=-5)) == "just now"


def test_freshness_real_live(latest) -> None:
    f = describe_freshness(latest, NOW, "books", "live", 36)
    assert f.text == "Data as of 2026-12-03 (UTC), last scraped 3 hours ago"
    assert not f.is_stale


def test_freshness_real_stale(latest) -> None:
    later = NOW + pd.Timedelta(hours=40)
    assert describe_freshness(latest, later, "books", "live", 36).is_stale


def test_freshness_simulated_never_stale(latest) -> None:
    later = NOW + pd.Timedelta(days=30)
    f = describe_freshness(latest, later, "simulated", "live", 36)
    assert not f.is_stale
    assert f.text.startswith("Simulated data as of 2026-12-03")


def test_freshness_fallback_never_implies_live(latest) -> None:
    later = NOW + pd.Timedelta(days=30)
    f = describe_freshness(latest, later, "books", "fallback", 36)
    assert f.text == "Showing bundled snapshot from 2026-12-03, live data unavailable"
    assert not f.is_stale


def test_window_flags_mark_movers_with_a_flag_inside_the_window() -> None:
    import pandas as pd

    from dashboard.transforms import price_movers, window_flags

    days = pd.to_datetime(["2026-11-28", "2026-11-29", "2026-12-01", "2026-12-06"])
    history = pd.DataFrame(
        {
            "run_date": list(days) * 2,
            "product_id": ["a"] * 4 + ["b"] * 4,
            "title": ["a"] * 4 + ["b"] * 4,
            "category": ["E10"] * 8,
            "price": [1.921, 2.921, 1.921, 1.879, 1.5, 1.5, 1.5, 1.4],
            "anomaly_flags": ["", "price_jump", "price_jump", "", "", "", "", ""],
        }
    )
    movers = price_movers(history, 7)
    flags = dict(zip(movers["product_id"], window_flags(history, movers), strict=True))
    assert flags == {"a": "price_jump", "b": ""}


def test_window_flags_with_no_flag_in_the_window_is_empty_text() -> None:
    import pandas as pd

    from dashboard.transforms import price_movers, window_flags

    history = pd.DataFrame(
        {
            "run_date": pd.to_datetime(["2026-11-29", "2026-12-06"]),
            "product_id": pd.array(["a", "a"], dtype="string"),
            "title": ["a", "a"],
            "category": ["E10", "E10"],
            "price": [1.9, 1.8],
            "anomaly_flags": pd.array(["", ""], dtype="string"),
        }
    )
    movers = price_movers(history, 7)
    assert window_flags(history, movers).tolist() == [""]
