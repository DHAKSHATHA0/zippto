"""Page 2: Night Operations."""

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
from app.data_loader import load_order_economics, query_duckdb_view
from app.filters import apply_order_filters, render_sidebar_filters
from app.formatters import fmt_inr, fmt_int, fmt_pct

render_page_header("Night Operations & Hourly Economics", "Post-Launch Hourly Demand, Cost Structure & SLA Performance (00:00–04:00 vs Day)", active_page="02_Night_Operations.py", badge="DEMO ACTUALS", badge_tone="blue")

filters = render_sidebar_filters()

try:
    oe = load_order_economics()
    filtered = apply_order_filters(oe, filters)
    if filtered.empty:
        st.warning("No orders match the current filters.")
        st.stop()

    hr_view = query_duckdb_view("v_hourly_profitability")
    nd_view = query_duckdb_view("v_night_day_comparison").set_index("day_night")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Night On-Time SLA", fmt_pct(nd_view.loc["Night", "on_time_pct"]), f"Day: {fmt_pct(nd_view.loc['Day', 'on_time_pct'])}")
    with c2:
        render_kpi_card("Night Refund Rate", fmt_pct(nd_view.loc["Night", "refund_rate_pct"]), f"Day: {fmt_pct(nd_view.loc['Day', 'refund_rate_pct'])}", negative=True)
    with c3:
        render_kpi_card("Night AOV", fmt_inr(nd_view.loc["Night", "aov_inr"], 2), f"Day: {fmt_inr(nd_view.loc['Day', 'aov_inr'], 2)}")
    with c4:
        render_kpi_card("Night Rider Cost / Order", "₹58.00", "Day (06–21h): ₹34.00")

    col1, col2 = st.columns(2)
    with col1:
        fig_h_ord = px.bar(hr_view, x="order_hour", y="orders", color="day_night",
                           color_discrete_map={"Night": COLORS["accent_cyan"], "Day": COLORS["accent_teal"]})
        st.plotly_chart(style_plotly(fig_h_ord, "Orders by Hour of Day (IST)"), use_container_width=True)
    with col2:
        fig_h_cm = px.bar(hr_view, x="order_hour", y="contribution_margin_inr", color="day_night",
                          color_discrete_map={"Night": COLORS["accent_red"], "Day": COLORS["accent_teal"]})
        st.plotly_chart(style_plotly(fig_h_cm, "Contribution Margin by Hour (INR)"), use_container_width=True)

    night_only_hr = hr_view[hr_view["order_hour"] < 4].copy()
    night_only_hr["order_share_pct"] = (100.0 * night_only_hr["orders"] / night_only_hr["orders"].sum()).round(2)
    st.subheader("Night Window Hourly Breakdown (00:00–03:59 IST)")
    st.dataframe(night_only_hr, use_container_width=True, hide_index=True)

    st.info(
        "**Key Operational Finding:** Hours **00:00–01:59** generate **71.8%** of all night orders (`21,077 / 29,343`), "
        "whereas **02:00–03:59** captures only **28.2%** while incurring half of the night's fixed store overhead."
    )
except Exception as exc:
    st.error(f"Error loading Night Operations: {exc}")
