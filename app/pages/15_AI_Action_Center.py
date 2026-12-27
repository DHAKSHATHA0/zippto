"""FastTrack Batch C Streamlit Page: Unified AI Action Center."""

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
APP_DIR = BASE_DIR / "app"
sys.path = [p for p in sys.path if Path(p).resolve() != APP_DIR]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import pandas as pd
import streamlit as st
from sqlalchemy import select
from app.components import render_page_header, render_kpi_card
from app.config import CUSTOM_CSS
from app.formatters import fmt_inr, fmt_int
from app.saas_client import build_tenant_context, saas_db_session
from backend.core.exceptions import ZipptoSaaSError
from backend.core.permissions import Role
from backend.core.tenant_context import TenantContext
from backend.database.models import ActionRecommendation
from backend.services.tenant_service import ensure_demo_workspace
from src.action_agent.recommendation_engine import RecommendationEngine
from src.action_agent.workflow_service import ActionWorkflowService

render_page_header("AI Action Center", "Observe → Diagnose → Recommend → Simulate → Approve/Reject → Track (Human-in-the-Loop Governance)", active_page="15_AI_Action_Center.py", badge="GOVERNANCE", badge_tone="teal")

with saas_db_session() as db:
    u = st.session_state.get("saas_user")
    bid = st.session_state.get("saas_business_id")
    if u and bid:
        ctx = build_tenant_context(db, u["user_id"], u["email"], bid)
    else:
        demo_biz = ensure_demo_workspace(db)
        ctx = TenantContext(
            user_id="demo_owner", email="demo@zippto.ai",
            business_id=demo_biz.business_id, role=Role.OWNER, is_demo=True,
        )
        st.info("Showing **Zippto Night Owl (Demo)**. Sign in on `00_Login_and_Workspace` for your own workspace.")

    if st.button("Generate / Refresh Recommendations"):
        try:
            created = RecommendationEngine.generate_for_business(db, ctx)
            st.success(f"Generated {len(created)} new recommendations (duplicates automatically prevented).")
        except ZipptoSaaSError as exc:
            st.error(exc.detail)

    rows = list(
        db.scalars(
            select(ActionRecommendation)
            .where(ActionRecommendation.business_id == ctx.business_id)
            .order_by(ActionRecommendation.priority_score.desc())
        ).all()
    )

    pending_cnt = sum(1 for r in rows if r.status == "PENDING_REVIEW")
    high_prio_cnt = sum(1 for r in rows if float(r.priority_score) >= 70.0)
    approved_cnt = sum(1 for r in rows if r.status == "APPROVED")
    completed_cnt = sum(1 for r in rows if r.status == "COMPLETED")
    est_opp = sum(float((r.expected_financial_impact or {}).get("net_financial_impact", 0.0)) for r in rows if r.status in ("PENDING_REVIEW", "APPROVED", "IN_PROGRESS", "COMPLETED"))

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_kpi_card("Pending Review", fmt_int(pending_cnt))
    with c2:
        render_kpi_card("High Priority (>=70)", fmt_int(high_prio_cnt))
    with c3:
        render_kpi_card("Est. Opportunity", fmt_inr(est_opp), "Modelled estimate")
    with c4:
        render_kpi_card("Approved", fmt_int(approved_cnt))
    with c5:
        render_kpi_card("Completed", fmt_int(completed_cnt))

    if not rows:
        st.info("No recommendations yet. Click **Generate / Refresh Recommendations** above.")
        st.stop()

    rec_table = [{
        "recommendation_id": r.recommendation_id,
        "priority": float(r.priority_score),
        "title": r.title,
        "action_type": r.action_type,
        "est_net_impact": float((r.expected_financial_impact or {}).get("net_financial_impact", 0.0)),
        "confidence": float(r.confidence_score),
        "status": r.status,
    } for r in rows]
    st.subheader("Recommendation Queue")
    st.dataframe(pd.DataFrame(rec_table), use_container_width=True, hide_index=True)

    sel_id = st.selectbox("Inspect Recommendation", [r.recommendation_id for r in rows], format_func=lambda rid: next(x.title for x in rows if x.recommendation_id == rid))
    rec = ActionWorkflowService.get_scoped_rec(db, ctx, sel_id)

    st.subheader(f"Detail: {rec.title}")
    st.write(f"**Problem:** {rec.problem_description}")
    st.write(f"**Recommended Action:** {rec.recommended_action}")
    st.write(f"**Evidence:** {rec.reason_evidence}")
    st.write(f"**Assumptions:** {rec.assumptions_methodology}")
    st.json({"baseline": rec.baseline_metrics, "expected_financial_impact": rec.expected_financial_impact, "priority_factors": rec.priority_factors})

    col_s, col_a, col_r = st.columns(3)
    if col_s.button("Simulate Impact Before Approval"):
        rec = ActionWorkflowService.run_and_attach_simulation(db, ctx, rec.recommendation_id)
        st.rerun()

    if rec.simulation_result:
        st.subheader("Simulation Result (Baseline vs. Simulated)")
        st.json(rec.simulation_result)

    if rec.status == "PENDING_REVIEW":
        comment = st.text_input("Reviewer Comment")
        if col_a.button("Approve Recommendation"):
            try:
                ActionWorkflowService.approve(db, ctx, rec.recommendation_id, comment=comment)
                st.success("Approved (advisory only — no external changes executed).")
                st.rerun()
            except ZipptoSaaSError as exc:
                st.error(exc.detail)
        rej_reason = st.text_input("Rejection Reason (if rejecting)")
        if col_r.button("Reject Recommendation"):
            try:
                ActionWorkflowService.reject(db, ctx, rec.recommendation_id, rejection_reason=rej_reason or "Rejected by reviewer", comment=comment)
                st.warning("Recommendation rejected.")
                st.rerun()
            except ZipptoSaaSError as exc:
                st.error(exc.detail)

    hist = ActionWorkflowService.get_history(db, ctx, rec.recommendation_id)
    st.subheader("Immutable Audit Trail")
    st.dataframe(pd.DataFrame([{"action": h.action, "from": h.from_status, "to": h.to_status, "actor": h.actor_user_id, "comment": h.comment, "timestamp": h.created_at} for h in hist]), use_container_width=True, hide_index=True)
