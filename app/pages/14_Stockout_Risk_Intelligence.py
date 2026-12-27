"""Unified Retail Inventory Intelligence Page (Stockout, Excess, Slow-Moving, Aging, Reorder & Financial Impact)."""

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
APP_DIR = BASE_DIR / "app"
sys.path = [p for p in sys.path if Path(p).resolve() != APP_DIR]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from decimal import Decimal
import pandas as pd
import plotly.express as px
import streamlit as st
from app.components import render_page_header, render_kpi_card, style_plotly
from app.config import COLORS, CUSTOM_CSS
from app.formatters import fmt_inr, fmt_int
from app.saas_client import build_tenant_context, saas_db_session
from backend.core.permissions import Role
from backend.core.tenant_context import TenantContext
from backend.database.repositories import TenantRepository
from backend.services.storage_service import StorageService
from backend.services.tenant_service import ensure_demo_workspace
from src.profit_intelligence.data_adapter import load_tenant_financial_frames
from src.stockout_intelligence.inventory_intelligence import evaluate_inventory_intelligence

render_page_header("Retail Inventory Intelligence", "Stockout Risks, Excess Stock, Slow-Moving & Dead Stock, Aging, Turnover & Advisory Reorder Quantities", active_page="14_Stockout_Risk_Intelligence.py", badge="SAAS ENGINE", badge_tone="teal")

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
        st.info("Showing **Zippto Night Owl (Demo)**. Upload an `inventory` CSV in a SaaS workspace on `11_Data_Onboarding_and_Imports` for full SKU inventory intelligence.")

    tx, _, profile, currency, _ = load_tenant_financial_frames(db, ctx)
    inv_ds = [d for d in TenantRepository.list_datasets(db, ctx.business_id) if d.dataset_type == "inventory"]
    inv_df = pd.read_csv(StorageService().resolve_tenant_file(ctx.business_id, inv_ds[0].stored_rel_path)) if inv_ds else pd.DataFrame()
    gm = float(profile.get("default_gross_margin_rate", profile.get("gross_margin_rate", 0.25)))

default_lt = st.sidebar.number_input("Fallback Lead Time (Days, 0=Unknown)", min_value=0.0, max_value=30.0, value=0.0, step=1.0)
horizon_d = st.sidebar.slider("Excess Planning Horizon (Days)", min_value=14, max_value=90, value=30)
review_d = st.sidebar.slider("Reorder Review Period (Days)", min_value=1, max_value=30, value=7)
carry_pct = st.sidebar.slider("Annual Carrying Cost (%)", min_value=5, max_value=40, value=20)

res = evaluate_inventory_intelligence(
    tx, inv_df, ctx.business_id, currency=currency, gross_margin_rate=gm,
    planning_horizon_days=horizon_d, review_period_days=review_d,
    annual_carrying_cost_rate=Decimal(str(carry_pct / 100.0)),
    default_lead_time_days=default_lt if default_lt > 0 else None,
)
summary = res["summary"]
items_df = pd.DataFrame([i.model_dump(mode="json") for i in res["items"]])

c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card("Critical Stockouts", fmt_int(summary.counts_by_risk_level.get("CRITICAL", 0)), f"High Risk: {fmt_int(summary.counts_by_risk_level.get('HIGH', 0))}", negative=summary.counts_by_risk_level.get("CRITICAL", 0) > 0)
with c2:
    render_kpi_card("Excess / Slow / Dead", f"{summary.excess_sku_count} / {summary.slow_moving_count} / {summary.dead_stock_count}", "Excess / Slow-Moving / Dead SKUs")
with c3:
    render_kpi_card("Recorded Inventory Value", fmt_inr(float(summary.total_recorded_inventory_value)), f"Carrying Cost/yr: {fmt_inr(float(summary.total_annual_carrying_cost))}")
with c4:
    render_kpi_card("Est. Working Capital Release", fmt_inr(float(summary.total_potential_working_capital_release)), f"Turnover: {summary.portfolio_turnover or '—'}x | DIO: {summary.portfolio_dio or '—'}d")

if items_df.empty:
    st.warning("No SKU/store pairs found.")
    st.stop()

col_f1, col_f2, col_f3 = st.columns(3)
sel_store = col_f1.selectbox("Store", ["All"] + sorted(items_df["store_id"].unique().tolist()))
sel_prod = col_f2.selectbox("Product", ["All"] + sorted(items_df["product_id"].unique().tolist()))
sel_cat = col_f3.selectbox("Category", ["All"] + sorted([c for c in items_df["category"].unique().tolist() if c]))

f_df = items_df.copy()
if sel_store != "All":
    f_df = f_df[f_df["store_id"] == sel_store]
if sel_prod != "All":
    f_df = f_df[f_df["product_id"] == sel_prod]
if sel_cat != "All":
    f_df = f_df[f_df["category"] == sel_cat]

t_stock, t_excess, t_aging, t_reorder = st.tabs(["Stockout Risks", "Excess & Slow-Moving", "Inventory Aging", "Advisory Reorder"])
with t_stock:
    cov = f_df.dropna(subset=["days_of_inventory"]).head(20)
    if not cov.empty:
        fig = px.bar(cov, x="product_id", y="days_of_inventory", color="risk_level",
                     color_discrete_map={"CRITICAL": COLORS["accent_red"], "HIGH": COLORS["accent_amber"], "MEDIUM": COLORS["accent_cyan"], "LOW": COLORS["accent_teal"]})
        st.plotly_chart(style_plotly(fig, "Days of Inventory by SKU (Top 20)"), use_container_width=True)
    st.dataframe(f_df[["store_id", "product_id", "available_quantity", "forecast_daily_demand", "days_of_inventory", "risk_level", "estimated_lost_sales", "explanation"]], use_container_width=True, hide_index=True)

with t_excess:
    st.dataframe(f_df[["store_id", "product_id", "available_quantity", "is_excess", "excess_units", "velocity_status", "days_since_last_sale", "excess_inventory_value", "potential_working_capital_release"]], use_container_width=True, hide_index=True)

with t_aging:
    age_counts = f_df.groupby("aging_bucket", as_index=False)["product_id"].count().rename(columns={"product_id": "sku_count"})
    fig_age = px.bar(age_counts, x="aging_bucket", y="sku_count", color_discrete_sequence=[COLORS["accent_amber"]])
    st.plotly_chart(style_plotly(fig_age, "Inventory Aging Buckets"), use_container_width=True)
    st.dataframe(f_df[["store_id", "product_id", "inventory_age_days", "aging_bucket", "aging_source", "inventory_turnover", "days_inventory_outstanding"]], use_container_width=True, hide_index=True)

with t_reorder:
    st.info(summary.financial_disclaimer)
    st.dataframe(f_df[["store_id", "product_id", "available_quantity", "confirmed_incoming_stock", "reserved_quantity", "reorder_position", "target_stock", "suggested_reorder_qty", "moq", "order_multiple"]], use_container_width=True, hide_index=True)
