"""Categories: price spread and key numbers per category."""

import streamlit as st

from dashboard.charts import category_price_chart
from dashboard.transforms import category_stats
from dashboard.ui import current_view, filter_caption, money_column, pct_column

view = current_view()
st.title("Categories")
filter_caption(view)

if view.latest.empty:
    st.info("No products match the current filters.", icon=":material/info:")
    st.stop()

stats = category_stats(view.latest)
st.caption(f"{len(stats)} categories, {len(view.latest):,} products in the latest run.")

st.subheader("Price distribution by category")
st.caption(
    "Each box spans the middle half of prices; the line inside is the median and the "
    "whiskers reach the cheapest and dearest book. Sorted by median price."
)
MIN_FOR_BOX = 3
counts = view.latest.dropna(subset=["price"])["category"].value_counts()
small = int((counts < MIN_FOR_BOX).sum())
if small == len(counts):
    st.info(
        f"Every category has fewer than {MIN_FOR_BOX} books here, too few to show a spread. "
        "See the table below.",
        icon=":material/info:",
    )
else:
    st.altair_chart(
        category_price_chart(view.latest, min_products=MIN_FOR_BOX), use_container_width=True
    )
    if small:
        st.caption(
            f"{small} categories with fewer than {MIN_FOR_BOX} books are left out of the chart; "
            "they're in the table below."
        )

st.subheader("Category summary")
st.dataframe(
    stats,
    hide_index=True,
    use_container_width=True,
    column_config={
        "category": "Category",
        "products": st.column_config.NumberColumn("Products", format="%d"),
        "avg_price": money_column("Average price"),
        "avg_rating": st.column_config.NumberColumn("Average rating (1-5)", format="%.1f"),
        "pct_in_stock": pct_column("% available"),
    },
)
st.caption(
    'Note: "Default" and "Add a comment" are real category labels on the source site '
    "They're shown as published, not renamed or merged."
)
