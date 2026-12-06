"""Stock alerts: what went out of stock or came back in the latest run, and what's running low."""

import streamlit as st

from dashboard.transforms import low_stock, stock_events
from dashboard.ui import current_view, empty_state, filter_caption, money_column

view = current_view()
st.title("Stock alerts")
filter_caption(view)

went_out, came_back = stock_events(view.changes)
low = low_stock(view.latest)
out_now = int((view.latest["stock_status"] == "OUT_OF_STOCK").sum())

cols = st.columns(4)
cols[0].metric("Went out of stock (latest run)", f"{len(went_out):,}")
cols[1].metric("Back in stock (latest run)", f"{len(came_back):,}")
cols[2].metric("Low stock now", f"{len(low):,}")
cols[3].metric("Out of stock now", f"{out_now:,}")

prev = view.report.get("prev_run_date")
run = view.report.get("run_date")
if prev and run:
    st.caption(f"Latest run {run} compared with the previous run {prev} (UTC).")

if went_out.empty and came_back.empty and low.empty:
    empty_state(view, "No stock changes in the latest run and nothing is low on stock.", "stock")
else:
    event_config = {
        "product_id": None,  # hide
        "title": st.column_config.TextColumn("Product", width="large"),
        "old_stock": "Was",
        "new_stock": "Now",
        "new_price": money_column("Price"),
    }
    for heading, frame, none_text in (
        ("Went out of stock", went_out, "Nothing went out of stock in the latest run."),
        ("Back in stock", came_back, "Nothing came back in stock in the latest run."),
    ):
        st.subheader(heading)
        if frame.empty:
            st.info(none_text, icon=":material/info:")
        else:
            st.dataframe(
                frame, hide_index=True, use_container_width=True, column_config=event_config
            )

    st.subheader("Low stock")
    if low.empty:
        st.info("No products are marked low on stock.", icon=":material/info:")
    else:
        st.dataframe(
            low,
            hide_index=True,
            use_container_width=True,
            column_config={
                "product_id": None,
                "title": st.column_config.TextColumn("Product", width="large"),
                "category": "Category",
                "price": money_column("Price"),
                "stock_qty": st.column_config.NumberColumn("Units left", format="%d"),
            },
        )
        st.caption(
            "LOW_STOCK is set by the scraper pipeline (5 or fewer units left); "
            "this dashboard shows it as delivered."
        )
