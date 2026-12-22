"""Station map (fuel only): stations coloured by price for one fuel."""

import pydeck as pdk
import streamlit as st

from dashboard.fuel_views import HEADLINE_FUEL, fit_view, fuel_order, map_points
from dashboard.ui import LABEL_NOTE, current_view, filter_caption

view = current_view()
st.title("Station map")
filter_caption(view)

fuels = fuel_order(view.latest["category"].dropna().unique())
if not view.is_fuel:
    st.info("The map is only available for fuel prices.", icon=":material/info:")
elif not fuels:
    st.info("Nothing matches the current filters.", icon=":material/info:")
else:
    default = fuels.index(HEADLINE_FUEL) if HEADLINE_FUEL in fuels else 0
    fuel = st.selectbox("Fuel", fuels, index=default, key="map_fuel")
    data = map_points(view.latest, fuel, view.symbol, view.settings.price_decimals)
    if data.points.empty:
        st.info(f"No station has a {fuel} price for the current filters.", icon=":material/info:")
    else:
        layer = pdk.Layer(
            "ScatterplotLayer",
            data=data.points,
            get_position="[longitude, latitude]",
            get_fill_color="color",
            get_line_color=[60, 60, 60],
            line_width_min_pixels=0.5,
            stroked=True,
            radius_min_pixels=4,
            radius_max_pixels=9,
            get_radius=400,
            pickable=True,
        )
        deck = pdk.Deck(
            layers=[layer],
            initial_view_state=pdk.ViewState(**fit_view(data.points)),
            map_style="light",
            tooltip={
                "html": "<b>{title}</b><br/>{price_text}<br/>Price set {updated_text}",
                "style": {"fontSize": "13px"},
            },
        )
        left, right = st.columns([3, 1])
        with left:
            st.pydeck_chart(deck, height=560)
        with right:
            st.markdown(f"**{fuel} price (€/L)**")
            st.caption(
                "Lighter is cheaper, darker is dearer. Each shade holds about the same "
                "number of stations (count after the dot)."
            )
            for (r, g, b), text in data.legend:
                st.markdown(
                    f'<span style="display:inline-block;width:12px;height:12px;'
                    f"background:rgb({r},{g},{b});border:1px solid #3c3c3c;"
                    f'margin-right:6px;border-radius:2px"></span>{text}',
                    unsafe_allow_html=True,
                )
        notes = [f"{len(data.points):,} stations with a {fuel} price in the latest official file."]
        if data.out_of_stock:
            notes.append(
                f"{data.out_of_stock:,} stations listing {fuel} as out of stock have no price "
                "and aren't drawn (see Fuel outages)."
            )
        if data.no_coordinates:
            notes.append(
                f"{data.no_coordinates:,} stations without usable coordinates aren't drawn."
            )
        notes.append("Hover a dot for its price and when the station last set it. " + LABEL_NOTE)
        st.caption(" ".join(notes))
