"""Page 3: City Performance."""

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
APP_DIR = BASE_DIR / "app"
sys.path = [p for p in sys.path if Path(p).resolve() != APP_DIR]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import plotly.express as px
import streamlit as st

from app.components import render_page_header, style_plotly
from app.config import COLORS, CUSTOM_CSS
from app.data_loader import load_order_economics, query_duckdb_view
from app.filters import apply_order_filters, render_sidebar_filters

render_page_header("City Performance Intelligence", "Four-City Comparison: Bengaluru, Mumbai, Gurugram, Hyderabad (Since Launch)", active_page="03_City_Performance.py", badge="DEMO ACTUALS", badge_tone="blue")

filters = render_sidebar_filters()

try:
    city_view = query_duckdb_view("v_city_profitability")
    city_filtered = city_view[city_view["city"].isin(filters["cities"])]
    night_c = city_filtered[city_filtered["day_night"] == "Night"].sort_values("contribution_margin_per_order_inr")

    if night_c.empty:
        st.warning("No night city data matches the selected filters.")
        st.stop()

    worst_city = night_c.iloc[0]
    st.error(
        f"**Weakest Night Market:** **{worst_city['city']}** at **₹{worst_city['contribution_margin_per_order_inr']:,.2f}/order** "
        f"(Total Night CM: ₹{worst_city['contribution_margin_inr']:,.2f} across {int(worst_city['orders']):,} orders)."
    )

    col1, col2 = st.columns(2)
    with col1:
        fig_cm = px.bar(city_filtered, x="city", y="contribution_margin_inr", color="day_night", barmode="group",
                        color_discrete_map={"Night": COLORS["accent_red"], "Day": COLORS["accent_teal"]})
        st.plotly_chart(style_plotly(fig_cm, "Day vs Night Contribution Margin by City (INR)"), use_container_width=True)
    with col2:
        fig_cmo = px.bar(night_c, x="city", y="contribution_margin_per_order_inr", text_auto=".2f",
                         color="contribution_margin_per_order_inr", color_continuous_scale=["#E63946", "#FFB703"])
        st.plotly_chart(style_plotly(fig_cmo, "Night Contribution Margin per Order by City (INR)"), use_container_width=True)

    oe = apply_order_filters(load_order_economics(), filters)
    if not oe.empty:
        heat = oe.groupby(["city", "order_hour"], as_index=False)["order_id"].count().pivot(
            index="city", columns="order_hour", values="order_id"
        ).fillna(0)
        fig_heat = px.imshow(heat, aspect="auto", color_continuous_scale="Blues", labels=dict(x="Hour (IST)", y="City", color="Orders"))
        st.plotly_chart(style_plotly(fig_heat, "City vs Hour Demand Heatmap", height=320), use_container_width=True)

    st.subheader("City Profitability Table")
    st.dataframe(city_filtered, use_container_width=True, hide_index=True)
except Exception as exc:
    st.error(f"Error loading City Performance: {exc}")
