"""Altair chart builders. Plain functions so tests can build every chart without Streamlit.

Colours: one blue for single series; the reserved status green/red only for PASS/FAIL
(always paired with a text label); grey for "not published by the source site".
"""

from __future__ import annotations

import math

import altair as alt
import pandas as pd

BLUE = "#257de0"
GOOD = "#0aac23"
CRITICAL = "#dc3c3d"
WARNING = "#fbb315"
MUTED = "#b5b5b5"

# SKIPPED (fuel: the official file wasn't usable yet) is a warning, not a failure.
STATUS_SCALE = alt.Scale(domain=["PASS", "SKIPPED", "FAIL"], range=[GOOD, WARNING, CRITICAL])


def products_per_run_chart(
    per_run: pd.DataFrame, y_title: str = "Products", x_title: str = "Run date (UTC)"
) -> alt.Chart:
    data = per_run.assign(run_day=per_run["run_date"].dt.strftime("%Y-%m-%d"))
    many = len(data) > 10
    base = alt.Chart(data).encode(
        x=alt.X("run_day:O", title=x_title, axis=alt.Axis(labelAngle=-45 if many else 0)),
        y=alt.Y("products:Q", title=y_title, scale=alt.Scale(zero=True)),
        tooltip=[
            alt.Tooltip("run_day:O", title="Date"),
            alt.Tooltip("products:Q", title=y_title),
        ],
    )
    line = base.mark_line(color=BLUE, strokeWidth=2)
    points = base.mark_point(color=BLUE, filled=True, size=30 if many else 70)
    return (line + points).properties(height=220)


def null_rate_chart(
    null_rates: pd.DataFrame,
    filled_label: str = "Scraped field",
    expected_label: str = "Not published by source site",
) -> alt.Chart:
    data = null_rates.assign(
        kind=null_rates["expected_empty"].map({True: expected_label, False: filled_label})
    )
    return (
        alt.Chart(data)
        .mark_bar(color=BLUE, cornerRadiusEnd=4)
        .encode(
            y=alt.Y("field:N", sort=None, title=None),
            x=alt.X(
                "null_pct:Q",
                title="Empty values (%)",
                scale=alt.Scale(domain=[0, 100]),
                axis=alt.Axis(values=[0, 25, 50, 75, 100]),
            ),
            color=alt.Color(
                "kind:N",
                title=None,
                scale=alt.Scale(domain=[filled_label, expected_label], range=[BLUE, MUTED]),
                legend=alt.Legend(orient="top", labelLimit=0),
            ),
            tooltip=[
                alt.Tooltip("field:N", title="Field"),
                alt.Tooltip("null_pct:Q", title="Empty (%)", format=".2f"),
                alt.Tooltip("kind:N", title="Type"),
            ],
        )
        .properties(height=alt.Step(24))
    )


MAX_RUN_TICKS = 10


def run_axis(labels: list[str]) -> alt.Axis:
    """Readable x-axis for one bar per run.

    Up to MAX_RUN_TICKS runs: every full label (books needs the start time to tell two runs
    on one day apart). More runs: about MAX_RUN_TICKS evenly spaced labels, shown flat as
    "Dec 20". The date is read from the label's first 10 characters and formatted in UTC, so
    it never shifts a day in the viewer's time zone. Bars and tooltips keep the full label.
    """
    if len(labels) <= MAX_RUN_TICKS:
        return alt.Axis(labelAngle=-45, labelLimit=0)
    step = math.ceil(len(labels) / MAX_RUN_TICKS)
    ticks = labels[::step]
    if labels[-1] not in ticks and len(labels) - 1 - labels.index(ticks[-1]) >= step / 2:
        ticks.append(labels[-1])  # show the newest run when it isn't crowded
    return alt.Axis(
        values=ticks,
        labelAngle=0,
        labelLimit=0,
        labelExpr="utcFormat(toDate(substring(datum.label, 0, 10)), '%b %-d')",
    )


def run_history_chart(
    runs: pd.DataFrame, y_title: str = "Clean rows", x_title: str = "Run"
) -> alt.Chart:
    bar = {"size": 36} if len(runs) <= MAX_RUN_TICKS else {}
    return (
        alt.Chart(runs)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, **bar)
        .encode(
            x=alt.X(
                "run_label:O",
                title=x_title,
                sort=None,
                axis=run_axis(runs["run_label"].astype(str).tolist()),
            ),
            y=alt.Y("rows:Q", title=y_title),
            color=alt.Color("status:N", scale=STATUS_SCALE, legend=alt.Legend(title="Status")),
            tooltip=[
                alt.Tooltip("run_label:O", title="Run"),
                alt.Tooltip("status:N", title="Status"),
                alt.Tooltip("rows:Q", title=y_title),
            ],
        )
        .properties(height=220)
    )


def price_history_chart(
    history: pd.DataFrame,
    currency_symbol: str = "£",
    decimals: int = 2,
    unit: str = "",
    x_title: str = "Run date (UTC)",
) -> alt.Chart:
    data = history.assign(run_day=history["run_date"].dt.strftime("%Y-%m-%d"))
    many = len(data) > 10
    fmt = f".{decimals}f"
    base = alt.Chart(data).encode(
        x=alt.X("run_day:O", title=x_title, axis=alt.Axis(labelAngle=-45 if many else 0)),
        y=alt.Y(
            "price:Q",
            title=f"Price ({currency_symbol}{unit})",
            scale=alt.Scale(zero=False),
            axis=alt.Axis(format=fmt),
        ),
        tooltip=[
            alt.Tooltip("run_day:O", title="Date"),
            alt.Tooltip("price:Q", title="Price", format=fmt),
            alt.Tooltip("stock_status:N", title="Stock"),
        ],
    )
    line = base.mark_line(color=BLUE, strokeWidth=2)
    points = base.mark_point(color=BLUE, filled=True, size=30 if many else 70)
    return (line + points).properties(height=260)


def category_price_chart(
    latest: pd.DataFrame, currency_symbol: str = "£", min_products: int = 1, unit: str = ""
) -> alt.Chart:
    """Box plot per category. Categories with fewer than `min_products` priced books are left
    out (a box of one or two books says nothing about spread)."""
    data = latest.dropna(subset=["price"])[["category", "price"]]
    counts = data["category"].value_counts()
    data = data[data["category"].isin(counts[counts >= min_products].index)]
    order = data.groupby("category")["price"].median().sort_values(ascending=False).index.tolist()
    return (
        alt.Chart(data)
        .mark_boxplot(color=BLUE, size=12, extent="min-max")
        .encode(
            y=alt.Y("category:N", sort=order, title=None),
            x=alt.X("price:Q", title=f"Price ({currency_symbol}{unit})"),
        )
        .properties(height=alt.Step(20))
    )
