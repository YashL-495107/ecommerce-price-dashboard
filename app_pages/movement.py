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
    window_flags,
)
from dashboard.ui import (
    LABEL_HEADER,
    LABEL_NOTE,
    current_view,
    empty_state,
    filter_caption,
    money_column,
    pct_column,
)

MAX_DAYS = 30
TOP_N = 10


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


view = current_view()
st.title("Price movement")
filter_caption(view)
item = "station price" if view.is_fuel else "product"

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
        a = f"{movers['from_date'].iloc[0]:%Y-%m-%d}"
        b = f"{movers['to_date'].iloc[0]:%Y-%m-%d}"
        if view.is_fuel:
            st.caption(
                f"Comparing the official files for {a} and {b}: "
                f"{plural(len(movers), item)} changed."
            )
        else:
            st.caption(f"Comparing {a} with {b}: {plural(len(movers), item)} changed price.")
        movers = movers.assign(flags=window_flags(view.history, movers))
        if view.is_fuel:
            movers = movers.merge(
                view.latest[["product_id", "department"]].drop_duplicates("product_id"),
                on="product_id",
                how="left",
            )
        config = {
            "title": st.column_config.TextColumn(
                LABEL_HEADER if view.is_fuel else "Product", width="large"
            ),
            "category": "Fuel" if view.is_fuel else "Category",
            "department": "Department",
            "old_price": money_column("Was", view),
            "new_price": money_column("Now", view),
            "pct_change": pct_column("Change", view, signed=True),
            "flags": st.column_config.TextColumn(
                "Pipeline flag",
                help="Anomaly flags sample 1 set on this row during the window, "
                "e.g. price_jump (a one-day move the pipeline marked as suspicious).",
            ),
        }
        cols = ["title", "category", "old_price", "new_price", "pct_change"]
        if (movers["flags"] != "").any():
            cols.append("flags")
        if view.is_fuel:
            cols.insert(2, "department")
        for heading, frame, none_text in (
            ("Biggest drops", biggest_drops(movers, TOP_N), "No price drops in this window."),
            ("Biggest rises", biggest_rises(movers, TOP_N), "No price rises in this window."),
        ):
            st.subheader(heading)
            if frame.empty:
                st.info(none_text, icon=":material/info:")
            else:
                st.dataframe(frame[cols], hide_index=True, width="stretch", column_config=config)
        flagged = int((movers["flags"] != "").sum())
        if flagged:
            st.caption(
                f"{plural(flagged, item)} in this window carry a pipeline flag. A flagged move "
                "can be a short spike in the published price rather than a lasting change: "
                "check its price history below before relying on it."
            )
        if view.is_fuel:
            st.caption(f"Ranked by % change. Fuels are compared only with themselves. {LABEL_NOTE}")

st.subheader(f"Price history for one {item}")
labels = product_labels(view.latest)
if not labels:
    st.info("Nothing matches the current filters.", icon=":material/info:")
else:
    options = list(labels)
    default = 0
    if movers is not None and not movers.empty:
        top = movers.loc[movers["pct_change"].abs().idxmax(), "product_id"]
        default = next((i for i, lbl in enumerate(options) if labels[lbl] == top), 0)
    choice = st.selectbox(
        f"{item.capitalize()} (type to search)", options, index=default, key=f"product_{view.mode}"
    )
    ph = price_history(view.history, labels[choice])
    st.altair_chart(
        price_history_chart(
            ph,
            view.symbol,
            view.settings.price_decimals,
            view.unit,
            x_title="Day the official file covers" if view.is_fuel else "Run date (UTC)",
        ),
        width="stretch",
    )
    priced = ph.dropna(subset=["price"])
    if len(ph) > len(priced):
        st.caption(
            f"Out of stock on {plural(len(ph) - len(priced), 'day')}: the official file gives "
            "no price then, so those days have no point on the chart."
        )
    if len(priced) > 1 and priced["price"].nunique() == 1:
        st.caption(f"Price unchanged across {plural(len(priced), 'run')}.")
