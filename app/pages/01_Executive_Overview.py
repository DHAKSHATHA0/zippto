"""Page 1: Executive Overview."""

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
APP_DIR = BASE_DIR / "app"
sys.path = [p for p in sys.path if Path(p).resolve() != APP_DIR]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import plotly.express as px
import streamlit as st

from app.components import render_page_header, render_kpi_card, style_plotly
from app.config import COLORS, CUSTOM_CSS
from app.data_loader import load_order_economics, load_stores, query_duckdb_view
from app.filters import apply_order_filters, render_sidebar_filters
from app.formatters import fmt_inr, fmt_int, fmt_pct

render_page_header("Executive Overview", "Actual Historical Performance — Cleaned Delivered Orders (IST)", active_page="01_Executive_Overview.py", badge="DEMO ACTUALS", badge_tone="blue")

filters = render_sidebar_filters()

try:
    oe = load_order_economics()
    stores = load_stores()
    filtered = apply_order_filters(oe, filters)

    if filtered.empty:
        st.warning("No orders match the current filter selection. Adjust sidebar filters.")
        st.stop()

    # Dynamic fixed store cost for filtered post-launch night scope
    sl_night = filtered[filtered["is_since_launch"].astype(bool) & filtered["is_night"].astype(bool)]
    n_night_stores = int(stores[stores["night_enabled"].astype(bool) & stores["city"].isin(filters["cities"])].shape[0])
    post_launch_weeks = max(0, min(16, filters["weeks"][1]) - max(9, filters["weeks"][0]) + 1)
    if filters["weeks"][1] >= 9 and "Night" in filters["day_night"]:
        fixed_night_cost = n_night_stores * (post_launch_weeks * 7) * 2300.0
    else:
        fixed_night_cost = 0.0

    total_orders = len(filtered)
    net_gmv = float(filtered["net_gmv"].sum())
    aov = float(filtered["gmv"].mean())
    overall_cm = float(filtered["variable_contribution_margin"].sum()) - fixed_night_cost
    night_orders = len(sl_night)
    night_cm = float(sl_night["variable_contribution_margin"].sum()) - fixed_night_cost
    night_cm_per_order = (night_cm / night_orders) if night_orders > 0 else 0.0
    night_share = (100.0 * night_orders / total_orders) if total_orders > 0 else 0.0

    if night_orders > 0:
        cust_counts = sl_night.groupby("customer_id").size()
        repeat_rate = 100.0 * float((cust_counts >= 2).sum()) / len(cust_counts)
    else:
        repeat_rate = 0.0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Delivered Orders", fmt_int(total_orders))
    with c2:
        render_kpi_card("Net GMV", fmt_inr(net_gmv))
    with c3:
        render_kpi_card("Average Order Value", fmt_inr(aov, 2))
    with c4:
        render_kpi_card("Overall Contribution Margin", fmt_inr(overall_cm), negative=overall_cm < 0)

    c5, c6, c7, c8 = st.columns(4)
    with c5:
        render_kpi_card("Night CM (Post-Launch)", fmt_inr(night_cm), negative=night_cm < 0)
    with c6:
        render_kpi_card("Night CM / Order", fmt_inr(night_cm_per_order, 2), negative=night_cm_per_order < 0)
    with c7:
        render_kpi_card("Night Order Share", fmt_pct(night_share))
    with c8:
        render_kpi_card("Night Repeat Rate", fmt_pct(repeat_rate))

    # Charts
    daily = filtered.groupby(["order_date", "day_night"], as_index=False).agg(orders=("order_id", "count"), net_gmv=("net_gmv", "sum"))
    col1, col2 = st.columns(2)
    with col1:
        fig_ord = px.line(daily, x="order_date", y="orders", color="day_night",
                          color_discrete_map={"Night": COLORS["accent_cyan"], "Day": COLORS["accent_teal"]})
        st.plotly_chart(style_plotly(fig_ord, "Daily Delivered Orders (Day vs Night)"), use_container_width=True)
    with col2:
        fig_gmv = px.line(daily, x="order_date", y="net_gmv", color="day_night",
                          color_discrete_map={"Night": COLORS["accent_amber"], "Day": COLORS["accent_teal"]})
        st.plotly_chart(style_plotly(fig_gmv, "Daily Net GMV Trend (INR)"), use_container_width=True)

    city_cm = query_duckdb_view("v_city_profitability")
    city_night = city_cm[(city_cm["day_night"] == "Night") & city_cm["city"].isin(filters["cities"])]
    col3, col4 = st.columns(2)
    with col3:
        fig_ccm = px.bar(city_night, x="city", y="contribution_margin_inr", text_auto=".2s",
                         color="contribution_margin_inr", color_continuous_scale=["#E63946", "#FFB703"])
        st.plotly_chart(style_plotly(fig_ccm, "Night Contribution Margin by City (Since Launch)"), use_container_width=True)
    with col4:
        hr = sl_night.groupby("order_hour", as_index=False)["order_id"].count().rename(columns={"order_id": "orders"})
        fig_hr = px.bar(hr, x="order_hour", y="orders", text_auto=True, color_discrete_sequence=[COLORS["accent_cyan"]])
        st.plotly_chart(style_plotly(fig_hr, "Hourly Night Demand Distribution (00:00–03:59 IST)"), use_container_width=True)

    st.markdown(
        """
        <div class="insight-box">
            <b>Executive Insights (Actual Historicals):</b><br>
            • <b>Profitability:</b> Night delivery is currently loss-making (-₹714,893 total CM; -₹24.36/order), while Day delivery is strongly profitable (+₹94.88/order).<br>
            • <b>Weakest City:</b> Hyderabad (-₹54.67/order) and Gurugram (-₹53.49/order) suffer severe losses due to low night order density (~23 orders/store-night).<br>
            • <b>Primary Cost Pressure:</b> Fixed night store overhead (₹2,300/store-night = ₹2.06M) plus ₹58/order rider cost and waived delivery fees.<br>
            • <b>Next Step:</b> Use the <b>NightOps Simulator</b> (Page 7) to test restricting hours to 00:00–02:00, focusing on Bengaluru & Mumbai, and restoring delivery fees.
        </div>
        """,
        unsafe_allow_html=True,
    )
except Exception as exc:
    st.error(f"Error loading Executive Overview: {exc}")
