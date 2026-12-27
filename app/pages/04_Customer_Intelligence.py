"""Page 4: Customer Intelligence."""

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
from app.data_loader import load_customer_cohorts, load_customer_features, load_customer_retention, load_customer_segments, load_spillover_analysis
from app.filters import apply_customer_filters, render_sidebar_filters
from app.formatters import fmt_inr, fmt_int, fmt_pct

render_page_header("Customer Intelligence & Retention", "Mutually Exclusive Segments, Night Repeat Tiers, Weekly Cohorts & Daytime Spillover", active_page="04_Customer_Intelligence.py", badge="DEMO ACTUALS", badge_tone="blue")

filters = render_sidebar_filters(show_segment_filter=True)

try:
    feat = apply_customer_filters(load_customer_features(), filters)
    seg_all = load_customer_segments()
    cohorts = load_customer_cohorts()
    ret = load_customer_retention()
    spill = load_spillover_analysis()

    if feat.empty:
        st.warning("No customers match the current filters.")
        st.stop()

    night_users = feat[feat["night_orders"] > 0]
    night_repeat = feat[feat["night_frequency_tier"] == "Night Repeat"]
    night_occ = feat[feat["night_frequency_tier"] == "Night Occasional"]
    rep_pct = (100.0 * len(night_repeat) / len(night_users)) if len(night_users) > 0 else 0.0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Filtered Active Customers", fmt_int(len(feat)))
    with c2:
        render_kpi_card("Night-Ordering Customers", fmt_int(len(night_users)), f"Repeat (2+): {fmt_int(len(night_repeat))}")
    with c3:
        render_kpi_card("Night Repeat Rate", fmt_pct(rep_pct), f"Occasional (1): {fmt_int(len(night_occ))}")
    with c4:
        render_kpi_card("Hybrid Customers", fmt_int((feat["segment"] == "Hybrid").sum()), "Omnichannel Day + Night")

    col1, col2 = st.columns(2)
    with col1:
        fig_seg = px.bar(seg_all, x="segment", y="avg_net_gmv_inr", color="segment", text_auto=".0f",
                         color_discrete_sequence=[COLORS["accent_teal"], COLORS["accent_cyan"], COLORS["accent_amber"]])
        st.plotly_chart(style_plotly(fig_seg, "Average 8-Week Net GMV by Segment (INR)"), use_container_width=True)
    with col2:
        fig_ret = px.line(ret[ret["cohort_type"].str.startswith("Segment:")], x="week_offset", y="weighted_retention_pct",
                          color="cohort_type", markers=True)
        st.plotly_chart(style_plotly(fig_ret, "Weekly Cohort Retention by Segment (%)"), use_container_width=True)

    st.subheader("Segment Economics & Historical Realized Value (8-Week Window — Not Forward LTV)")
    st.dataframe(seg_all, use_container_width=True, hide_index=True)

    st.subheader("Daytime Spillover: Descriptive Correlation vs. Causal RCT")
    st.dataframe(spill[["comparison", "evidence_type", "group_a_n", "group_a_day_orders_per_user", "group_b_n", "group_b_day_orders_per_user", "p_value_day_orders", "interpretation"]], use_container_width=True, hide_index=True)
except Exception as exc:
    st.error(f"Error loading Customer Intelligence: {exc}")
