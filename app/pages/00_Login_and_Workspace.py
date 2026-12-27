"""SaaS Product Page: Login, Registration, Workspace Selector, and Create Business."""

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
APP_DIR = BASE_DIR / "app"
sys.path = [p for p in sys.path if Path(p).resolve() != APP_DIR]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import streamlit as st
from app.components import render_page_header
from app.config import CUSTOM_CSS
from app.saas_client import build_tenant_context, saas_db_session
from backend.analytics.existing_engine_adapter import ExistingEngineAdapter
from backend.core.exceptions import ZipptoSaaSError
from backend.services.auth_service import AuthService
from backend.services.business_service import BusinessService

render_page_header("Zippto 2.0 — Account & Business Workspaces", "Multi-Tenant Retail Profit Intelligence SaaS", active_page="00_Login_and_Workspace.py", badge="SAAS", badge_tone="teal")

if "saas_user" not in st.session_state:
    st.session_state.saas_user = None
if "saas_business_id" not in st.session_state:
    st.session_state.saas_business_id = None

if st.session_state.saas_user is None:
    tab_login, tab_reg, tab_demo = st.tabs(["Login", "Register", "Zippto Demo Case Study"])
    with tab_login:
        with st.form("login_form"):
            email = st.text_input("Email")
            pw = st.text_input("Password", type="password")
            if st.form_submit_button("Sign In"):
                try:
                    with saas_db_session() as db:
                        res = AuthService.login(db, email, pw)
                        u = res["user"]
                        st.session_state.saas_user = {"user_id": u.user_id, "email": u.email, "full_name": u.full_name}
                        st.session_state.saas_token = res["access_token"]
                    st.success("Signed in!")
                    st.rerun()
                except ZipptoSaaSError as exc:
                    st.error(exc.detail)
    with tab_reg:
        with st.form("register_form"):
            r_name = st.text_input("Full Name")
            r_email = st.text_input("Work Email")
            r_pw = st.text_input("Password (min 8 chars)", type="password")
            if st.form_submit_button("Create Account"):
                try:
                    with saas_db_session() as db:
                        AuthService.register(db, r_email, r_name, r_pw)
                    st.success("Account created! Please sign in on the Login tab.")
                except ZipptoSaaSError as exc:
                    st.error(exc.detail)
    with tab_demo:
        st.info("Explore the audited 16-week **Zippto Night Owl** case study in the isolated Demo Workspace (`01_Executive_Overview` through `09_Data_Quality`).")
else:
    u = st.session_state.saas_user
    col_h1, col_h2 = st.columns([4, 1])
    col_h1.success(f"Signed in as **{u['full_name']}** (`{u['email']}`)")
    if col_h2.button("Logout"):
        st.session_state.saas_user = None
        st.session_state.saas_business_id = None
        st.rerun()

    with saas_db_session() as db:
        businesses = BusinessService.list_user_businesses(db, u["user_id"])

    st.subheader("Select or Create a Business Workspace")
    if businesses:
        opts = {f"{b['business'].business_name} ({b['business'].business_type} | {b['role']})": b["business"].business_id for b in businesses}
        selected_label = st.selectbox("Your Authorized Workspaces", list(opts.keys()))
        st.session_state.saas_business_id = opts[selected_label]

        with saas_db_session() as db:
            ctx = build_tenant_context(db, u["user_id"], u["email"], st.session_state.saas_business_id)
            summary = ExistingEngineAdapter.get_profit_summary(db, ctx)
        st.json(summary)
    else:
        st.info("You do not belong to any business workspace yet. Create your first business below.")

    with st.expander("Create New Business Workspace"):
        with st.form("create_biz_form"):
            b_name = st.text_input("Business Name (e.g., FreshMart Operations)")
            b_type = st.selectbox("Business Type", ["Grocery", "Quick commerce", "Supermarket", "Convenience store", "General retail"])
            b_curr = st.text_input("Currency", value="INR")
            b_tz = st.text_input("Timezone", value="Asia/Kolkata")
            if st.form_submit_button("Create Business"):
                try:
                    with saas_db_session() as db:
                        biz, _ = BusinessService.create_business(db, u["user_id"], b_name, b_type, currency=b_curr, timezone=b_tz)
                        st.session_state.saas_business_id = biz.business_id
                    st.success(f"Created workspace '{b_name}'!")
                    st.rerun()
                except ZipptoSaaSError as exc:
                    st.error(exc.detail)
