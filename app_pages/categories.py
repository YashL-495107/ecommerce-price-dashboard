"""Categories (books) / Fuel types (fuel): price spread and key numbers per group."""

import streamlit as st

from dashboard.charts import category_price_chart
from dashboard.fuel_views import fuel_type_stats
from dashboard.transforms import category_stats
from dashboard.ui import current_view, filter_caption, money_column, pct_column

MIN_FOR_BOX = 3

view = current_view()
fuel = view.is_fuel
group, groups = ("fuel", "fuels") if fuel else ("category", "categories")
item, items = ("station price", "station prices") if fuel else ("book", "books")

st.title("Fuel types" if fuel else "Categories")
filter_caption(view)


def spread_chart() -> None:
    st.subheader(f"Price distribution by {'fuel' if fuel else 'category'}")
    st.caption(
        "Each box spans the middle half of prices; the line inside is the median and the "
        f"whiskers reach the cheapest and dearest {item}. Sorted by median price."
    )
    counts = view.latest.dropna(subset=["price"])["category"].value_counts()
    small = int((counts < MIN_FOR_BOX).sum())
    if small == len(counts):
        st.info(
            f"Every {group} has fewer than {MIN_FOR_BOX} {items} here, too few to show a "
            "spread. See the table below.",
            icon=":material/info:",
        )
        return
    st.altair_chart(
        category_price_chart(view.latest, view.symbol, MIN_FOR_BOX, view.unit), width="stretch"
    )
    if small:
        st.caption(
            f"{small} {groups} with fewer than {MIN_FOR_BOX} {items} are left out of the chart; "
            "they're in the table below."
        )


if view.latest.empty:
    st.info("Nothing matches the current filters.", icon=":material/info:")
elif fuel:
    stats = fuel_type_stats(view.latest)
    st.caption(
        f"{len(stats)} fuels, {len(view.latest):,} station prices in the latest official file."
    )
    spread_chart()
    st.subheader("Fuel summary")
    st.dataframe(
        stats,
        hide_index=True,
        width="stretch",
        column_config={
            "category": "Fuel",
            "prices": st.column_config.NumberColumn("Station prices", format="%d"),
            "stations": st.column_config.NumberColumn("Stations", format="%d"),
            "median_price": money_column("Median (€/L)", view),
            "mean_price": money_column("Mean (€/L)", view),
            "pct_available": pct_column("% available", view),
        },
    )
    st.caption(
        "Median and mean use stations with a price for that fuel; out-of-stock rows have no "
        "price but count towards % available. Each fuel is summarised on its own."
    )
else:
    stats = category_stats(view.latest)
    st.caption(f"{len(stats)} categories, {len(view.latest):,} products in the latest run.")
    spread_chart()
    st.subheader("Category summary")
    st.dataframe(
        stats,
        hide_index=True,
        width="stretch",
        column_config={
            "category": "Category",
            "products": st.column_config.NumberColumn("Products", format="%d"),
            "avg_price": money_column("Average price", view),
            "avg_rating": st.column_config.NumberColumn("Average rating (1-5)", format="%.1f"),
            "pct_in_stock": pct_column("% available", view),
        },
    )
    st.caption(
        'Note: "Default" and "Add a comment" are real category labels on the source site. '
        "They're shown as published, not renamed or merged."
    )
