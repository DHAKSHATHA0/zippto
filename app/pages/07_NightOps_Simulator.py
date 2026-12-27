"""Page 7: NightOps Simulator (Interactive)."""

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
from app.data_loader import load_customer_features, load_nightops_tables, load_order_economics, load_stores
from app.filters import ALL_CITIES, render_sidebar_filters
from app.formatters import fmt_inr, fmt_int
from src.analytics.database import load_cost_params
from src.nightops.scenario_config import ScenarioConfig
from src.nightops.scenario_engine import prepare_base_night_orders, run_scenario

render_page_header("NightOps Interactive Decision Simulator", "Simulate Operating, Pricing, MOV, Targeting, and Cost Levers (Powered by Phase 4 Accounting)", active_page="07_NightOps_Simulator.py", badge="SIMULATED", badge_tone="amber")

render_sidebar_filters()

try:
    oe = load_order_economics()
    cf = load_customer_features()
    stores = load_stores()
    costs = load_cost_params()
    base_night = prepare_base_night_orders(oe, cf)
    gm = float(costs["gross_margin_on_goods"])

    st.subheader("Configure Custom NightOps Scenario")
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        sim_cities = st.multiselect("Operating Cities", options=ALL_CITIES, default=ALL_CITIES)
        sim_hours = st.multiselect("Operating Hours (IST)", options=[0, 1, 2, 3], default=[0, 1, 2, 3])
        sim_stores = st.slider("Night Stores per City", min_value=1, max_value=4, value=4)
    with col_b:
        fee_mode = st.selectbox("Delivery Fee Strategy", options=["baseline_actual", "flat", "free_all", "targeted_free"], index=1)
        flat_fee = st.slider("Flat Delivery Fee (₹)", min_value=0, max_value=50, value=30, step=5)
        target_seg = st.selectbox("Target Segment (if targeted_free)", options=["Hybrid", "Night-Only", "Night Repeat", "Night Occasional"])
    with col_c:
        mov_val = st.selectbox("Minimum Order Value (₹)", options=[0, 500, 550, 600], index=0)
        store_cost = st.slider("Night Store Cost / Store-Night (₹)", min_value=1000, max_value=3000, value=2300, step=100)
        assumption_case = st.selectbox("Demand Assumption Case", options=["conservative", "base", "optimistic"], index=1)
        avail_riders = st.slider("Available Riders / City-Hour", min_value=5, max_value=30, value=15)

    if not sim_cities or not sim_hours:
        st.warning("Select at least one city and one operating hour to run the simulation.")
        st.stop()

    cfg = ScenarioConfig(
        name="Custom Interactive Scenario",
        cities=sim_cities,
        operating_hours=sim_hours,
        stores_per_city=sim_stores,
        delivery_fee_mode=fee_mode,
        flat_delivery_fee_inr=float(flat_fee),
        free_delivery_target_segment=target_seg if fee_mode == "targeted_free" else None,
        mov_threshold_inr=float(mov_val),
        store_cost_per_store_night_inr=float(store_cost),
        available_riders_per_city_hour=avail_riders,
        assumption_case=assumption_case,
    )

    base_res = run_scenario(ScenarioConfig(name="Current Operations"), base_night, stores, gross_margin_rate=gm)
    sim_res = run_scenario(cfg, base_night, stores, gross_margin_rate=gm)
    bs = base_res["summary"]
    ss = sim_res["summary"]
    delta_cm = ss["contribution_margin_inr"] - bs["contribution_margin_inr"]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Simulated Orders (56N)", fmt_int(ss["orders"]), f"Baseline: {fmt_int(bs['orders'])}")
    with c2:
        render_kpi_card("Simulated Net Revenue", fmt_inr(ss["net_revenue_inr"]), f"Fixed Cost: {fmt_inr(ss['fixed_cost_inr'])}")
    with c3:
        render_kpi_card("Simulated Contribution Margin", fmt_inr(ss["contribution_margin_inr"]), f"Delta vs Base: {fmt_inr(delta_cm)}", negative=ss["contribution_margin_inr"] < 0)
    with c4:
        render_kpi_card("CM / Order & Riders", fmt_inr(ss["cm_per_order_inr"], 2), f"Peak Riders: {ss['peak_riders_required']} | Shortages: {ss['capacity_shortages']}", negative=ss["cm_per_order_inr"] < 0)

    st.info(
        "**Disclosed Assumptions (Simulated — Not Actuals):** "
        + "; ".join(f"{a['lever']} [{a['evidence_type']}]: {a['source']}" for a in sim_res["assumptions"])
    )

    st.subheader("Pre-Computed Management Scenario Comparison (15 Scenarios)")
    comp = load_nightops_tables()["comparison"]
    fig_comp = px.bar(comp.sort_values("contribution_margin_inr"), x="contribution_margin_inr", y="scenario", orientation="h",
                      color="is_profitable", color_discrete_map={True: COLORS["accent_teal"], False: COLORS["accent_red"]})
    st.plotly_chart(style_plotly(fig_comp, "Contribution Margin Across Management Scenarios (INR)", height=480), use_container_width=True)
    st.dataframe(comp, use_container_width=True, hide_index=True)
except Exception as exc:
    st.error(f"Error in NightOps Simulator: {exc}")
