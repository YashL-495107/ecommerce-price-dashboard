"""Altair chart builders. Plain functions so tests can build every chart without Streamlit.

Colours: one blue for single series; the reserved status green/red only for PASS/FAIL
(always paired with a text label); grey for "not published by the source site".
"""

from __future__ import annotations

import altair as alt
import pandas as pd

BLUE = "#257de0"
GOOD = "#0aac23"
CRITICAL = "#dc3c3d"
MUTED = "#b5b5b5"

STATUS_SCALE = alt.Scale(domain=["PASS", "FAIL"], range=[GOOD, CRITICAL])


def products_per_run_chart(per_run: pd.DataFrame) -> alt.Chart:
    data = per_run.assign(run_day=per_run["run_date"].dt.strftime("%Y-%m-%d"))
    base = alt.Chart(data).encode(
        x=alt.X("run_day:O", title="Run date (UTC)", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("products:Q", title="Products", scale=alt.Scale(zero=True)),
        tooltip=[alt.Tooltip("run_day:O", title="Run date"), alt.Tooltip("products:Q")],
    )
    line = base.mark_line(color=BLUE, strokeWidth=2)
    points = base.mark_point(color=BLUE, filled=True, size=70)
    return (line + points).properties(height=220)


def null_rate_chart(null_rates: pd.DataFrame) -> alt.Chart:
    data = null_rates.assign(
        kind=null_rates["expected_empty"].map(
            {True: "Not published by source site", False: "Scraped field"}
        )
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
                scale=alt.Scale(
                    domain=["Scraped field", "Not published by source site"], range=[BLUE, MUTED]
                ),
                legend=alt.Legend(orient="top", labelLimit=0),
            ),
            tooltip=[
                alt.Tooltip("field:N", title="Field"),
                alt.Tooltip("null_pct:Q", title="Empty (%)", format=".1f"),
                alt.Tooltip("kind:N", title="Type"),
            ],
        )
        .properties(height=alt.Step(24))
    )


def run_history_chart(runs: pd.DataFrame) -> alt.Chart:
    return (
        alt.Chart(runs)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=36)
        .encode(
            x=alt.X("run_label:O", title="Run", sort=None, axis=alt.Axis(labelAngle=-30)),
            y=alt.Y("rows:Q", title="Clean rows"),
            color=alt.Color("status:N", scale=STATUS_SCALE, legend=alt.Legend(title="Status")),
            tooltip=[
                alt.Tooltip("run_label:O", title="Run"),
                alt.Tooltip("status:N", title="Status"),
                alt.Tooltip("rows:Q", title="Clean rows"),
            ],
        )
        .properties(height=220)
    )


def price_history_chart(history: pd.DataFrame, currency_symbol: str = "£") -> alt.Chart:
    data = history.assign(run_day=history["run_date"].dt.strftime("%Y-%m-%d"))
    base = alt.Chart(data).encode(
        x=alt.X("run_day:O", title="Run date (UTC)", axis=alt.Axis(labelAngle=0)),
        y=alt.Y(
            "price:Q",
            title=f"Price ({currency_symbol})",
            scale=alt.Scale(zero=False),
            axis=alt.Axis(format=".2f"),
        ),
        tooltip=[
            alt.Tooltip("run_day:O", title="Run date"),
            alt.Tooltip("price:Q", title="Price", format=".2f"),
            alt.Tooltip("stock_status:N", title="Stock"),
        ],
    )
    line = base.mark_line(color=BLUE, strokeWidth=2)
    points = base.mark_point(color=BLUE, filled=True, size=70)
    return (line + points).properties(height=260)


def category_price_chart(
    latest: pd.DataFrame, currency_symbol: str = "£", min_products: int = 1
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
            x=alt.X("price:Q", title=f"Price ({currency_symbol})"),
        )
        .properties(height=alt.Step(20))
    )
