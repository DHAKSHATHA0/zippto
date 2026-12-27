"""Page 5: Experiment Analysis."""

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
from app.data_loader import load_experiment_tables, load_phase4_summary
from app.filters import render_sidebar_filters
from app.formatters import fmt_inr, fmt_int, fmt_pct

render_page_header("A/B Experiment Analysis (Free Delivery vs. Control)", "Intention-to-Treat User-Level Analysis (N = 42,000 Assigned Customers)", active_page="05_Experiment_Analysis.py", badge="EXPERIMENT", badge_tone="teal")

render_sidebar_filters()

try:
    exp = load_experiment_tables()
    p4 = load_phase4_summary()
    rand = p4["randomization"]
    stats_df = exp["stats"]
    weekly_df = exp["weekly"]

    primary = stats_df[stats_df["metric"].str.contains("Primary")].iloc[0]
    var_cm = stats_df[stats_df["metric"].str.contains("Night Variable CM per Assigned User")].iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Assigned Population", fmt_int(rand["total_assigned"]), f"T: {fmt_int(rand['free_delivery_assigned'])} | C: {fmt_int(rand['control_assigned'])}")
    with c2:
        render_kpi_card("Primary Lift (Orders/User)", f"+{primary['rel_lift_pct']:.2f}%", f"95% CI: [{primary['lift_ci_low_pct']:.2f}%, {primary['lift_ci_high_pct']:.2f}%]")
    with c3:
        render_kpi_card("Statistical Significance", f"p = {primary['p_value']:.2e}", f"SRM p={rand['srm_p_value']} | Pre-A/A p={rand['pre_orders_p_value']}")
    with c4:
        render_kpi_card("Variable CM / Assigned User", fmt_inr(var_cm["abs_diff"], 2), f"{var_cm['rel_lift_pct']:.2f}% vs Control", negative=True)

    col1, col2 = st.columns(2)
    with col1:
        fig_wk = px.line(weekly_df, x="experiment_week", y="order_lift_pct", markers=True,
                         color_discrete_sequence=[COLORS["accent_cyan"]])
        fig_wk.add_hline(y=0, line_dash="dash", line_color="#ADB5BD")
        st.plotly_chart(style_plotly(fig_wk, "Weekly Novelty Decay: Night Order Lift (%) Over Weeks 1–8"), use_container_width=True)
    with col2:
        fig_cm = px.line(weekly_df, x="experiment_week", y=["t_var_cm_per_user_inr", "c_var_cm_per_user_inr"], markers=True)
        st.plotly_chart(style_plotly(fig_cm, "Weekly Night Variable CM per Assigned User (INR)"), use_container_width=True)

    st.subheader("Complete ITT Statistical Results & 95% Bootstrap CIs")
    st.dataframe(stats_df, use_container_width=True, hide_index=True)

    st.warning(
        "**Experiment Verdict:** Free delivery **statistically increases** night orders (+14.86%, p=1.66e-10), "
        "but **decays to 0% by Week 8** (-0.03%, p=0.994) and **destroys -₹12.73 of variable margin per assigned user**. "
        "Session-level conversion denominators are unavailable; all metrics use assigned users (ITT)."
    )
except Exception as exc:
    st.error(f"Error loading Experiment Analysis: {exc}")
