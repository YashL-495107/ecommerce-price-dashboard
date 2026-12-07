"""Stock alerts (books) / Fuel outages (fuel): what changed in the latest run and what's out now."""

import streamlit as st

from dashboard.fuel_views import (
    BUCKET_OLDER,
    BUCKET_RECENT,
    BUCKET_UNKNOWN,
    RECENT_OUTAGE_DAYS,
    ongoing_outages,
    outage_events,
)
from dashboard.transforms import low_stock, stock_events
from dashboard.ui import (
    LABEL_HEADER,
    LABEL_NOTE,
    current_view,
    date_column,
    empty_state,
    filter_caption,
    money_column,
)

view = current_view()


def fuel_outages() -> None:
    st.title("Fuel outages")
    filter_caption(view)
    started, ended = outage_events(view.changes)
    ongoing = ongoing_outages(view.latest)
    recent = ongoing[ongoing["bucket"] == BUCKET_RECENT]
    older = ongoing[ongoing["bucket"] == BUCKET_OLDER]
    unknown = ongoing[ongoing["bucket"] == BUCKET_UNKNOWN]

    cols = st.columns(4)
    cols[0].metric("Outages started (latest run)", f"{len(started):,}")
    cols[1].metric("Outages ended (latest run)", f"{len(ended):,}")
    cols[2].metric(
        f"Ongoing, started in the last {RECENT_OUTAGE_DAYS} days",
        f"{len(recent):,}",
    )
    cols[3].metric(f"Ongoing, older than {RECENT_OUTAGE_DAYS} days", f"{len(older):,}")

    prev = view.report.get("prev_run_date")
    run = view.report.get("run_date")
    if prev and run:
        st.caption(f"Official file for {run} compared with the one for {prev}.")
    st.caption(
        "An outage is a station + fuel the official file lists as out of stock (it then gives "
        "no price). The file doesn't say why. Ages are counted up to the day the newest file "
        "covers."
    )

    event_config = {
        "product_id": None,
        "title": st.column_config.TextColumn(LABEL_HEADER, width="large"),
        "category": "Fuel",
        "department": "Department",
        "new_price": None,  # always empty for an outage
    }
    st.subheader("Started in the latest run")
    if started.empty:
        st.info("No outages started in the latest run.", icon=":material/info:")
    else:
        st.dataframe(started, hide_index=True, width="stretch", column_config=event_config)
    st.subheader("Ended in the latest run")
    if ended.empty:
        st.info("No outages ended in the latest run.", icon=":material/info:")
    else:
        st.dataframe(
            ended,
            hide_index=True,
            width="stretch",
            column_config={**event_config, "new_price": money_column("Price now", view)},
        )

    ongoing_config = {
        "product_id": None,
        "bucket": None,
        "title": st.column_config.TextColumn(LABEL_HEADER, width="large"),
        "category": "Fuel",
        "department": "Department",
        "shortage_since": date_column("Out of stock since"),
        "days_out": st.column_config.NumberColumn("Days", format="%d"),
    }
    st.subheader("Ongoing outages")
    if ongoing.empty:
        st.info("Nothing is out of stock in the latest file.", icon=":material/info:")
    else:
        tabs = st.tabs(
            [
                f"Started in the last {RECENT_OUTAGE_DAYS} days ({len(recent):,})",
                f"Older than {RECENT_OUTAGE_DAYS} days ({len(older):,})",
            ]
            + ([f"Start date not given ({len(unknown):,})"] if not unknown.empty else [])
        )
        frames = [recent, older] + ([unknown] if not unknown.empty else [])
        for tab, frame in zip(tabs, frames, strict=True):
            with tab:
                if frame.empty:
                    st.info("None in this group.", icon=":material/info:")
                else:
                    st.dataframe(
                        frame, hide_index=True, width="stretch", column_config=ongoing_config
                    )
        st.caption(
            f"Split by when the outage started, so long-listed outages don't hide recent ones. "
            f"{LABEL_NOTE}"
        )


def books_stock() -> None:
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
        empty_state(
            view, "No stock changes in the latest run and nothing is low on stock.", "stock"
        )
        return
    event_config = {
        "product_id": None,  # hide
        "title": st.column_config.TextColumn("Product", width="large"),
        "old_stock": "Was",
        "new_stock": "Now",
        "new_price": money_column("Price", view),
    }
    for heading, frame, none_text in (
        ("Went out of stock", went_out, "Nothing went out of stock in the latest run."),
        ("Back in stock", came_back, "Nothing came back in stock in the latest run."),
    ):
        st.subheader(heading)
        if frame.empty:
            st.info(none_text, icon=":material/info:")
        else:
            st.dataframe(frame, hide_index=True, width="stretch", column_config=event_config)

    st.subheader("Low stock")
    if low.empty:
        st.info("No products are marked low on stock.", icon=":material/info:")
    else:
        st.dataframe(
            low,
            hide_index=True,
            width="stretch",
            column_config={
                "product_id": None,
                "title": st.column_config.TextColumn("Product", width="large"),
                "category": "Category",
                "price": money_column("Price", view),
                "stock_qty": st.column_config.NumberColumn("Units left", format="%d"),
            },
        )
        st.caption(
            "LOW_STOCK is set by the scraper pipeline (5 or fewer units left); "
            "this dashboard shows it as delivered."
        )


if view.is_fuel:
    fuel_outages()
else:
    books_stock()
