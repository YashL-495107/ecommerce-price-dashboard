"""Price movement: biggest drops and rises over N days, and one product's price history."""

import streamlit as st

from dashboard.charts import price_history_chart
from dashboard.transforms import (
    biggest_drops,
    biggest_rises,
    clamp_days,
    history_span_days,
    price_history,
    price_movers,
    product_labels,
)
from dashboard.ui import current_view, empty_state, filter_caption, money_column, pct_column

MAX_DAYS = 30
TOP_N = 10


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


view = current_view()
st.title("Price movement")
filter_caption(view)

span = history_span_days(view.history)
movers = None
if span == 0:
    empty_state(
        view, "Price movement needs at least two runs to compare; only one is available.", "span"
    )
else:
    requested = st.slider(
        "Look back (days)", 1, MAX_DAYS, value=min(7, MAX_DAYS), key=f"days_{view.mode}"
    )
    days, clamped = clamp_days(requested, span)
    if clamped:
        st.info(
            f"Only {plural(span, 'day')} of history available, so the comparison covers "
            f"{plural(days, 'day')}.",
            icon=":material/info:",
        )
    movers = price_movers(view.history, days)
    if movers.empty:
        empty_state(view, f"No price changes in the last {plural(days, 'day')}.", "movers")
    else:
        st.caption(
            f"Comparing {movers['from_date'].iloc[0]:%Y-%m-%d} with "
            f"{movers['to_date'].iloc[0]:%Y-%m-%d}: {plural(len(movers), 'product')} changed price."
        )
        config = {
            "title": st.column_config.TextColumn("Product", width="large"),
            "category": "Category",
            "old_price": money_column("Was"),
            "new_price": money_column("Now"),
            "pct_change": pct_column("Change", signed=True),
        }
        cols = ["title", "category", "old_price", "new_price", "pct_change"]
        for heading, frame, none_text in (
            ("Biggest drops", biggest_drops(movers, TOP_N), "No price drops in this window."),
            ("Biggest rises", biggest_rises(movers, TOP_N), "No price rises in this window."),
        ):
            st.subheader(heading)
            if frame.empty:
                st.info(none_text, icon=":material/info:")
            else:
                st.dataframe(
                    frame[cols], hide_index=True, use_container_width=True, column_config=config
                )

st.subheader("Price history for one product")
labels = product_labels(view.latest)
if not labels:
    st.info("No products match the current filters.", icon=":material/info:")
else:
    options = list(labels)
    default = 0
    if movers is not None and not movers.empty:
        top = movers.loc[movers["pct_change"].abs().idxmax(), "product_id"]
        default = next((i for i, lbl in enumerate(options) if labels[lbl] == top), 0)
    choice = st.selectbox(
        "Product (type to search)", options, index=default, key=f"product_{view.mode}"
    )
    ph = price_history(view.history, labels[choice])
    st.altair_chart(price_history_chart(ph), use_container_width=True)
    if len(ph) > 1 and ph["price"].nunique() == 1:
        st.caption(f"Price unchanged across {plural(len(ph), 'run')}.")
