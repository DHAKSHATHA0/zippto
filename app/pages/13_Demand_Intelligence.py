"""Phase 13.1 Streamlit Page: Retail Demand Intelligence."""

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
APP_DIR = BASE_DIR / "app"
sys.path = [p for p in sys.path if Path(p).resolve() != APP_DIR]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from app.components import render_page_header, render_kpi_card, style_plotly
from app.config import COLORS, CUSTOM_CSS
from app.saas_client import build_tenant_context, saas_db_session
from backend.core.permissions import Role
from backend.core.tenant_context import TenantContext
from backend.services.tenant_service import ensure_demo_workspace
from src.demand_intelligence.aggregation import aggregate_demand
from src.demand_intelligence.forecaster import generate_tenant_demand_forecast
from src.profit_intelligence.data_adapter import load_tenant_financial_frames

render_page_header("Retail Demand Intelligence", "Data Readiness, Demand Trends, Chronological Model Selection & Uncertainty Bounds", active_page="13_Demand_Intelligence.py", badge="SAAS ENGINE", badge_tone="teal")

with saas_db_session() as db:
    u = st.session_state.get("saas_user")
    bid = st.session_state.get("saas_business_id")
    if u and bid:
        ctx = build_tenant_context(db, u["user_id"], u["email"], bid)
    else:
        demo_biz = ensure_demo_workspace(db)
        ctx = TenantContext(
            user_id="demo", email="demo@zippto.ai",
            business_id=demo_biz.business_id, role=Role.VIEWER, is_demo=True,
        )
        st.info("Showing **Zippto Night Owl (Demo Case Study)**. Sign in on `00_Login_and_Workspace` for your business.")

    tx, _, _, currency, tz = load_tenant_financial_frames(db, ctx)

if tx.empty:
    st.warning("No sales transactions found for this workspace. Upload sales data on `11_Data_Onboarding_and_Imports`.")
    st.stop()

col_f1, col_f2, col_f3 = st.columns(3)
stores = ["All"] + sorted(tx["store_id"].dropna().astype(str).unique().tolist()) if "store_id" in tx.columns else ["All"]
prods = ["All"] + sorted(tx["product_id"].dropna().astype(str).unique().tolist()) if "product_id" in tx.columns else ["All"]
cats = ["All"] + sorted(tx["category"].dropna().astype(str).unique().tolist()) if "category" in tx.columns else ["All"]

sel_store = col_f1.selectbox("Store Filter", stores)
sel_prod = col_f2.selectbox("Product Filter", prods)
sel_cat = col_f3.selectbox("Category Filter", cats)

res = generate_tenant_demand_forecast(
    tx,
    horizon_days=14,
    store_id=None if sel_store == "All" else sel_store,
    product_id=None if sel_prod == "All" else sel_prod,
    category=None if sel_cat == "All" else sel_cat,
    expected_currency=currency,
    expected_timezone=tz,
)

rd = res["readiness"]
c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card("Readiness Status", "READY" if rd["is_ready"] else "BLOCKED", f"History: {rd['history_days']} days")
with c2:
    render_kpi_card("Missing Dates", str(rd["missing_dates_count"]), f"Duplicates: {rd['duplicate_transactions']}")
with c3:
    render_kpi_card("Selected Model", res["model_used"] or "N/A", f"Horizon: {res.get('forecast_horizon_days', 0)}d")
with c4:
    fresh_lbl = "Historical Forecast" if res.get("is_historical_forecast") else "Current Forecast"
    render_kpi_card("Forecast Status", fresh_lbl if res["status"] == "OK" else "Blocked")

if rd["warnings"]:
    st.warning("Data Quality Warnings: " + " | ".join(rd["warnings"]))

if res["status"] != "OK":
    st.error("Forecast blocked: " + " | ".join(rd["blocking_reasons"]))
    st.stop()

fc_df = pd.DataFrame(res["forecast"])
fig = go.Figure()
fig.add_trace(go.Scatter(x=fc_df["forecast_date"], y=fc_df["upper_bound"], mode="lines", line=dict(width=0), showlegend=False))
fig.add_trace(go.Scatter(x=fc_df["forecast_date"], y=fc_df["lower_bound"], mode="lines", line=dict(width=0),
                         fill="tonexty", fillcolor="rgba(58, 134, 255, 0.18)", name="95% Uncertainty Band"))
fig.add_trace(go.Scatter(x=fc_df["forecast_date"], y=fc_df["predicted_units"], mode="lines+markers",
                         line=dict(color=COLORS["accent_cyan"], width=2.5), name="Predicted Units"))
st.plotly_chart(style_plotly(fig, "14-Day Retail Demand Forecast (Net Units)"), use_container_width=True)

st.subheader("Chronological Model Accuracy Comparison")
st.dataframe(pd.DataFrame(res["evaluation"]), use_container_width=True, hide_index=True)

if "store_id" in tx.columns:
    st_agg = aggregate_demand(tx, group_cols=["store_id"], freq="D").groupby("store_id", as_index=False)["net_units_sold"].sum()
    fig_s = px.bar(st_agg.sort_values("net_units_sold", ascending=False).head(15), x="store_id", y="net_units_sold",
                   color_discrete_sequence=[COLORS["accent_teal"]])
    st.plotly_chart(style_plotly(fig_s, "Historical Net Units Sold by Store (Top 15)"), use_container_width=True)
