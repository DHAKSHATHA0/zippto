"""SaaS Product Page: Business Settings, Stores, Subscription Plan & Team Members (RBAC)."""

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
from sqlalchemy import select
from app.config import CUSTOM_CSS
from app.saas_client import build_tenant_context, saas_db_session
from backend.core.exceptions import ZipptoSaaSError
from backend.core.permissions import Permission
from backend.database.models import Store
from backend.database.repositories import TenantRepository
from backend.services.business_service import BusinessService
from backend.services.data_quality_service import DataQualityService
from backend.services.membership_service import MembershipService
from backend.services.subscription_service import SubscriptionService

render_page_header("Business Settings, Stores & Team", "Manage Workspace Profile, Stores, Team Roles & Subscription Limits", active_page="10_Business_Settings_and_Team.py", badge="WORKSPACE", badge_tone="teal")

if not st.session_state.get("saas_user") or not st.session_state.get("saas_business_id"):
    st.warning("Please sign in and select a business workspace on `00_Login_and_Workspace` first.")
    st.stop()

u = st.session_state.saas_user
bid = st.session_state.saas_business_id

with saas_db_session() as db:
    ctx = build_tenant_context(db, u["user_id"], u["email"], bid)
    biz = TenantRepository.get_business_scoped(db, bid)
    members = MembershipService.list_members(db, ctx)
    stores = list(db.scalars(select(Store).where(Store.business_id == bid)).all())
    usage = SubscriptionService.get_usage(db, bid)
    plans = SubscriptionService.ensure_default_plans(db)
    dq = DataQualityService.assess_business(db, bid, is_demo=ctx.is_demo)

st.subheader(f"Workspace: {biz.business_name} (Role: {ctx.role.value})")
if biz.is_demo:
    st.info("This is the **Zippto Night Owl Demonstration Workspace**. Create your own workspace on `00_Login_and_Workspace` for pilot retail operations.")

# Onboarding checklist
has_stores = len(stores) > 0 or dq["record_counts_by_type"]["stores"] > 0 or ctx.is_demo
has_sales = dq["record_counts_by_type"]["sales_transactions"] > 0 or ctx.is_demo
done_steps = sum([True, has_stores, has_sales, len(members) >= 1])
st.progress(done_steps / 4, text=f"Onboarding Progress: {done_steps}/4 steps complete ({int(done_steps / 4 * 100)}%)")

tab_profile, tab_stores, tab_team, tab_plan = st.tabs(["Business Profile", "Stores", "Team & Roles", "Subscription & Usage"])

with tab_profile:
    with st.form("biz_settings_form"):
        new_name = st.text_input("Business Name", value=biz.business_name)
        new_curr = st.text_input("Currency", value=biz.currency)
        new_tz = st.text_input("Timezone", value=biz.timezone)
        if st.form_submit_button("Save Settings"):
            try:
                with saas_db_session() as db:
                    ctx2 = build_tenant_context(db, u["user_id"], u["email"], bid)
                    BusinessService.update_business(db, ctx2, {"business_name": new_name, "currency": new_curr, "timezone": new_tz})
                st.success("Business settings updated.")
                st.rerun()
            except ZipptoSaaSError as exc:
                st.error(exc.detail)

with tab_stores:
    st.caption(f"Stores used: **{usage['stores_used']} / {usage['limits'].get('max_stores')}** (Plan: `{usage['plan_code']}`)")
    if stores:
        st.dataframe(
            pd.DataFrame([{"store_id": s.store_id, "store_name": s.store_name, "city": s.city, "store_type": s.store_type} for s in stores]),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No stores added yet. Add your first store below or upload a `stores` CSV.")
    with st.form("add_store_form"):
        s_name = st.text_input("Store Name (e.g., Indiranagar Flagship)")
        s_city = st.text_input("City (e.g., Bengaluru)")
        s_type = st.selectbox("Store Type", ["retail", "supermarket", "dark_store", "warehouse"])
        if st.form_submit_button("Add Store"):
            try:
                with saas_db_session() as db:
                    ctx2 = build_tenant_context(db, u["user_id"], u["email"], bid)
                    ctx2.assert_permission(Permission.MANAGE_OPERATIONS)
                    SubscriptionService.check_store_limit(db, bid)
                    st_row = Store(business_id=bid, store_name=s_name.strip(), city=s_city.strip(), store_type=s_type)
                    db.add(st_row)
                    db.commit()
                st.success(f"Store '{s_name}' added.")
                st.rerun()
            except ZipptoSaaSError as exc:
                st.error(exc.detail)

with tab_team:
    st.caption(f"Team members used: **{usage['members_used']} / {usage['limits'].get('max_members')}**")
    mem_rows = [{"user_id": usr.user_id, "email": usr.email, "full_name": usr.full_name, "role": m.role} for m, usr in members]
    st.dataframe(pd.DataFrame(mem_rows), use_container_width=True, hide_index=True)
    with st.form("invite_member_form"):
        inv_email = st.text_input("Invite Registered User by Email")
        inv_role = st.selectbox("Role", ["ADMIN", "ANALYST", "VIEWER", "OWNER"])
        if st.form_submit_button("Add Member"):
            try:
                with saas_db_session() as db:
                    ctx2 = build_tenant_context(db, u["user_id"], u["email"], bid)
                    MembershipService.add_member(db, ctx2, inv_email, inv_role)
                st.success(f"Added {inv_email} as {inv_role}.")
                st.rerun()
            except ZipptoSaaSError as exc:
                st.error(exc.detail)

with tab_plan:
    c1, c2, c3 = st.columns(3)
    c1.metric("Current Plan", f"{usage['plan_code']} ({usage['status']})")
    c2.metric("Stores", f"{usage['stores_used']} / {usage['limits'].get('max_stores')}")
    c3.metric("Monthly Imported Rows", f"{usage['monthly_imported_rows']:,} / {usage['limits'].get('max_monthly_imported_rows'):,}")
    st.caption("Configurable SaaS limits (no billing/payment gateway enabled in pilot foundation).")

    plan_codes = [p.plan_code for p in plans]
    with st.form("plan_form"):
        sel_plan = st.selectbox("Assign Plan", plan_codes, index=plan_codes.index(usage["plan_code"]) if usage["plan_code"] in plan_codes else 0)
        sel_status = st.selectbox("Subscription Status", ["TRIAL", "ACTIVE", "PAST_DUE", "SUSPENDED"], index=["TRIAL", "ACTIVE", "PAST_DUE", "SUSPENDED"].index(usage["status"]))
        if st.form_submit_button("Update Plan Assignment"):
            try:
                with saas_db_session() as db:
                    ctx2 = build_tenant_context(db, u["user_id"], u["email"], bid)
                    ctx2.assert_permission(Permission.MANAGE_BUSINESS)
                    SubscriptionService.update_subscription(db, bid, u["user_id"], plan_code=sel_plan, status=sel_status)
                st.success(f"Updated plan to {sel_plan} ({sel_status}).")
                st.rerun()
            except ZipptoSaaSError as exc:
                st.error(exc.detail)
