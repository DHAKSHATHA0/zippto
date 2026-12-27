"""SaaS Product Page: Data Onboarding (CSV Inspection, Interactive Column Mapping, Validation & Import History)."""

import json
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
from backend.core.exceptions import ZipptoSaaSError
from backend.database.repositories import TenantRepository
from backend.services.onboarding_service import CANONICAL_SCHEMAS, OnboardingService

render_page_header("Data Onboarding & Import History", "Upload, Detect Structure, Map Columns, Validate & Import Tenant-Isolated Retail CSV Datasets", active_page="11_Data_Onboarding_and_Imports.py", badge="INGESTION", badge_tone="teal")

if not st.session_state.get("saas_user") or not st.session_state.get("saas_business_id"):
    st.warning("Please sign in and select a business workspace on `00_Login_and_Workspace` first.")
    st.stop()

u = st.session_state.saas_user
bid = st.session_state.saas_business_id

ds_type = st.selectbox("Dataset Category", list(CANONICAL_SCHEMAS.keys()))
spec = CANONICAL_SCHEMAS[ds_type]
st.info(f"Required canonical fields for `{ds_type}`: `{spec['required']}`")

uploaded = st.file_uploader("Upload CSV File", type=["csv"])

if uploaded is not None:
    raw_bytes = uploaded.getvalue()
    try:
        inspection = OnboardingService.inspect_csv(ds_type, raw_bytes, sample_limit=10)
        st.subheader("1. Detected Structure & Sample Preview")
        st.caption(f"Detected **{inspection['row_count']}** rows and **{len(inspection['detected_columns'])}** columns.")
        st.dataframe(pd.DataFrame(inspection["sample_rows"]), use_container_width=True, hide_index=True)

        st.subheader("2. Interactive Column Mapping")
        canonical_options = ["(keep as-is)"] + sorted(set(spec["required"] + spec["numeric"] + spec["timestamp"]))
        interactive_map = {}
        cols_ui = st.columns(3)
        for idx, src_col in enumerate(inspection["detected_columns"]):
            default_target = inspection["suggested_mapping"].get(src_col, "(keep as-is)")
            default_idx = canonical_options.index(default_target) if default_target in canonical_options else 0
            choice = cols_ui[idx % 3].selectbox(
                f"Map `{src_col}` ->",
                canonical_options,
                index=default_idx,
                key=f"map_{ds_type}_{src_col}",
            )
            if choice != "(keep as-is)" and choice != src_col:
                interactive_map[src_col] = choice

        if inspection["missing_required_after_suggestion"] and not interactive_map:
            st.warning(f"Missing required canonical fields unless mapped above: {inspection['missing_required_after_suggestion']}")

        if st.button("3. Validate & Confirm Import", type="primary"):
            with saas_db_session() as db:
                ctx = build_tenant_context(db, u["user_id"], u["email"], bid)
                imp = OnboardingService.create_and_process_import(
                    db=db,
                    ctx=ctx,
                    dataset_type=ds_type,
                    original_filename=uploaded.name,
                    content=raw_bytes,
                    mapping_config=interactive_map,
                )
            if imp.status == "COMPLETED":
                st.success(f"Import `{imp.import_id}` COMPLETED: {imp.accepted_rows} accepted, {imp.rejected_rows} rejected.")
            else:
                st.error(f"Import `{imp.import_id}` FAILED: {imp.validation_errors}")
    except ZipptoSaaSError as exc:
        st.error(exc.detail)
    except Exception as exc:
        st.error(f"Could not inspect uploaded file: {exc}")

st.subheader("Import History")
with saas_db_session() as db:
    imports = TenantRepository.list_imports(db, bid)
if imports:
    hist = [{
        "import_id": i.import_id,
        "dataset_type": i.dataset_type,
        "filename": i.original_filename,
        "checksum": i.file_checksum[:12],
        "status": i.status,
        "rows": i.row_count,
        "accepted": i.accepted_rows,
        "rejected": i.rejected_rows,
        "errors": "; ".join(i.validation_errors or []),
        "created_at": i.created_at,
    } for i in imports]
    st.dataframe(pd.DataFrame(hist), use_container_width=True, hide_index=True)
else:
    st.info("No imports recorded for this workspace yet.")
