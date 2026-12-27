"""SaaS Product Page: Profit Leak Radar (Automated Margin Loss Detection)."""

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
APP_DIR = BASE_DIR / "app"
sys.path = [p for p in sys.path if Path(p).resolve() != APP_DIR]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import pandas as pd
import plotly.express as px
import streamlit as st
from app.components import render_page_header, render_kpi_card, style_plotly
from app.config import COLORS, CUSTOM_CSS
from app.formatters import fmt_inr, fmt_int
from app.saas_client import build_tenant_context, saas_db_session
from backend.core.permissions import Role
from backend.core.tenant_context import TenantContext
from backend.profit_radar.leak_detector import ProfitLeakDetector
from backend.services.tenant_service import ensure_demo_workspace

render_page_header("Profit Leak Radar", "Automated Margin-Leakage Detection, Severity Ranking & Actionable Turnaround Recommendations", active_page="12_Profit_Leak_Radar.py", badge="SAAS ENGINE", badge_tone="teal")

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
        st.info("Showing **Zippto Night Owl (Demo Case Study)**. Sign in on `00_Login_and_Workspace` to scan your own business.")
    radar = ProfitLeakDetector.scan(db, ctx)

c1, c2, c3 = st.columns(3)
with c1:
    render_kpi_card("Active Workspace", radar["business_name"], f"Currency: {radar['currency']}")
with c2:
    render_kpi_card("Detected Leaks", fmt_int(radar["leak_count"]), "Ranked by financial impact")
with c3:
    render_kpi_card("Total Night / Margin Leak", fmt_inr(radar["total_detected_leak_inr"]), negative=radar["total_detected_leak_inr"] > 0)

if not radar["leaks"]:
    st.success("No major profit leaks detected for this workspace (or no sales data uploaded yet).")
    st.stop()

df_leaks = pd.DataFrame(radar["leaks"])
fig = px.bar(
    df_leaks.sort_values("impact_inr"),
    x="impact_inr",
    y="dimension",
    color="severity",
    orientation="h",
    color_discrete_map={"CRITICAL": COLORS["accent_red"], "HIGH": COLORS["accent_amber"], "MEDIUM": COLORS["accent_cyan"]},
)
st.plotly_chart(style_plotly(fig, "Detected Profit Leaks by Financial Impact", height=360), use_container_width=True)

st.subheader("Prioritized Profit Leak Breakdown & Recommended Actions")
st.dataframe(
    df_leaks[["severity", "category", "dimension", "impact_inr", "unit_metric", "root_cause", "recommended_action"]],
    use_container_width=True,
    hide_index=True,
)
