"""Download: the currently filtered product table as a CSV that opens cleanly in Excel."""

import streamlit as st

from dashboard.export import export_filename, to_excel_csv
from dashboard.ui import current_view, date_column, filter_caption, money_column

view = current_view()
st.title("Download")
filter_caption(view)

table = view.latest
run_date = view.bundle.latest["run_date"].max()
st.write(
    f"**{len(table):,} products** from the latest run, with the sidebar filters applied. "
    "The file is UTF-8 with a BOM, so Excel shows £ and accented titles correctly."
)
if view.mode == "simulated":
    st.caption("Simulated rows keep `is_simulated = true` and the file name ends in _SIMULATED.")
if view.is_fallback:
    st.caption("Live data is unavailable: this file contains the bundled snapshot.")

st.download_button(
    "Download CSV",
    data=to_excel_csv(table),
    file_name=export_filename(view.mode, run_date),
    mime="text/csv",
    icon=":material/download:",
    type="primary",
    disabled=table.empty,
)

st.subheader("Preview")
st.dataframe(
    table.head(100),
    hide_index=True,
    use_container_width=True,
    column_order=[
        "title",
        "category",
        "price",
        "stock_status",
        "stock_qty",
        "rating",
        "run_date",
        "is_simulated",
    ],  # fmt: skip
    column_config={
        "title": st.column_config.TextColumn("Product", width="large"),
        "category": "Category",
        "price": money_column("Price"),
        "stock_status": "Stock",
        "stock_qty": st.column_config.NumberColumn("Units", format="%d"),
        "rating": st.column_config.NumberColumn("Rating", format="%d"),
        "run_date": date_column("Run date"),
        "is_simulated": "Simulated",
    },
)
st.caption("The preview shows the key columns; the download has all 17.")
if len(table) > 100:
    st.caption(f"Showing the first 100 of {len(table):,} rows; the download has them all.")
