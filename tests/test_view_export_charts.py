import io

import pandas as pd

from dashboard import charts, quality, transforms
from dashboard.config import load_config
from dashboard.export import export_filename, to_excel_csv
from dashboard.filters import Filters
from dashboard.loaders import DataBundle
from dashboard.view import build_view

NOW = pd.Timestamp("2026-12-03T10:00:00Z")
BOOKS = load_config().modes["books"]


def bundle(latest, history, changes, report, mode="books") -> DataBundle:
    return DataBundle(mode, "live", latest, history, changes, report)


def test_build_view_unfiltered_keeps_everything(latest, history, changes, report) -> None:
    v = build_view(bundle(latest, history, changes, report), Filters(), NOW, BOOKS)
    assert len(v.latest) == 3 and len(v.history) == len(history) and len(v.changes) == 2
    assert not v.is_filtered and v.is_books and not v.is_fallback


def test_build_view_filters_history_and_changes(latest, history, changes, report) -> None:
    v = build_view(
        bundle(latest, history, changes, report), Filters(categories=("Poetry",)), NOW, BOOKS
    )
    assert set(v.history["product_id"]) == {"A"}
    assert v.changes["product_id"].tolist() == ["A"]


def test_export_has_bom_and_round_trips(latest) -> None:
    data = to_excel_csv(latest)
    assert data.startswith("﻿".encode())
    back = pd.read_csv(io.BytesIO(data), encoding="utf-8-sig")
    assert len(back) == len(latest)
    assert back["run_date"].iloc[0] == "2026-12-03"


def test_export_filename_marks_simulated() -> None:
    day = pd.Timestamp("2026-12-03")
    assert export_filename("books", day) == "products_2026-12-03.csv"
    assert export_filename("simulated", day) == "products_2026-12-03_SIMULATED.csv"


def test_null_rate_axis_ticks_every_25(report) -> None:
    spec = charts.null_rate_chart(quality.null_rate_frame(report)).to_dict()
    assert spec["encoding"]["x"]["axis"]["values"] == [0, 25, 50, 75, 100]


def test_every_chart_builds(latest, history, report) -> None:
    specs = [
        charts.products_per_run_chart(transforms.products_per_run(history)),
        charts.null_rate_chart(quality.null_rate_frame(report)),
        charts.run_history_chart(quality.run_history(report, history, None).runs),
        charts.price_history_chart(transforms.price_history(history, "A")),
        charts.category_price_chart(latest),
    ]
    for chart in specs:
        assert chart.to_dict()  # raises if the spec is invalid


def test_run_axis_keeps_full_labels_for_a_few_runs() -> None:
    labels = ["2026-12-04 06:31", "2026-12-05 06:30", "2026-12-06 06:29"]
    axis = charts.run_axis(labels).to_dict()
    assert "values" not in axis and "labelExpr" not in axis


def test_run_axis_for_many_runs_has_few_flat_date_labels() -> None:
    days = pd.date_range("2026-11-06", periods=46).strftime("%Y-%m-%d").tolist()
    labels = days[:44] + ["2026-12-20 #2"] + days[44:]  # 47 runs, one retried day
    axis = charts.run_axis(labels).to_dict()
    assert len(axis["values"]) <= charts.MAX_RUN_TICKS + 1
    assert axis["values"][0] == labels[0] and set(axis["values"]) <= set(labels)
    assert axis["labelAngle"] == 0 and axis["labelLimit"] == 0  # no rotation, no truncation
    assert "utcFormat" in axis["labelExpr"] and "%b %-d" in axis["labelExpr"]
