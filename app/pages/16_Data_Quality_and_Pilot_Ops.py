"""SaaS Product Page: Data Quality Center & Pilot Operational Analytics."""

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
APP_DIR = BASE_DIR / "app"
sys.path = [p for p in sys.path if Path(p).resolve() != APP_DIR]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import pandas as pd
import streamlit as st
from app.components import render_page_header
from app.config import CUSTOM_CSS
from app.saas_client import build_tenant_context, saas_db_session
from backend.services.data_quality_service import DataQualityService
from backend.services.product_analytics_service import ProductAnalyticsService
from backend.services.subscription_service import SubscriptionService

render_page_header("Data Quality Center & Pilot Operations", "Dataset Readiness, Quality Diagnostics, Usage Limits & Operational Telemetry", active_page="16_Data_Quality_and_Pilot_Ops.py", badge="PILOT OPS", badge_tone="blue")

if not st.session_state.get("saas_user") or not st.session_state.get("saas_business_id"):
    st.warning("Please sign in and select a business workspace on `00_Login_and_Workspace` first.")
    st.stop()

u = st.session_state.saas_user
bid = st.session_state.saas_business_id

with saas_db_session() as db:
    build_tenant_context(db, u["user_id"], u["email"], bid)
    dq = DataQualityService.assess_business(db, bid, is_demo=False)
    usage = SubscriptionService.get_usage(db, bid)
    ops = ProductAnalyticsService.get_platform_summary(db, business_id=bid)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Completed Imports", dq["completed_imports"])
c2.metric("Accepted Records", f"{dq['accepted_rows']:,}")
c3.metric("Rejected / Duplicates", f"{dq['rejected_or_duplicate_rows']:,}")
c4.metric("Freshness (Hours)", str(dq["data_freshness_hours"]) if dq["data_freshness_hours"] is not None else "No data")

if dq["warnings"]:
    for w in dq["warnings"]:
        st.warning(w)
else:
    st.success("No data quality warnings detected for current datasets.")

st.subheader("Intelligence Feature Readiness")
readiness_rows = [
    {"Feature": k.replace("_", " ").title(), "Status": "READY" if v["ready"] else "BLOCKED", "Details": v["reason"]}
    for k, v in dq["feature_readiness"].items()
]
st.dataframe(pd.DataFrame(readiness_rows), use_container_width=True, hide_index=True)

st.subheader("Dataset Coverage & Quality Checks")
col_l, col_r = st.columns(2)
with col_l:
    st.write("**Imported Records by Canonical Type**")
    st.dataframe(
        pd.DataFrame([{"Dataset": k, "Rows": v} for k, v in dq["record_counts_by_type"].items()]),
        use_container_width=True,
        hide_index=True,
    )
with col_r:
    st.write("**Quality Diagnostics**")
    st.dataframe(
        pd.DataFrame([{"Check": k, "Count / Flag": str(v)} for k, v in dq["quality_checks"].items()]),
        use_container_width=True,
        hide_index=True,
    )

st.subheader("Pilot Operational Telemetry (Workspace-Scoped)")
o1, o2, o3, o4 = st.columns(4)
o1.metric("Import Success Rate", f"{ops['import_success_rate_pct']}%")
o2.metric("Usable Records", f"{ops['usable_records_pct']}%")
o3.metric("Recommendations Generated", ops["recommendations_generated"])
o4.metric("Recommendations Approved", ops["recommendations_approved"])
st.caption(f"Plan: `{usage['plan_code']}` ({usage['status']}) — Operational telemetry excludes customer financial PII.")
