"""Page 9: Data Quality Center."""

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
from app.data_loader import load_data_quality_audit
from app.filters import render_sidebar_filters
from app.formatters import fmt_inr, fmt_int

render_page_header("Data Quality & ETL Audit Center", "Phase 2 Cleaning Pipeline, Foreign-Key Integrity & DuckDB Reconciliation", active_page="09_Data_Quality.py", badge="ETL AUDIT", badge_tone="blue")

render_sidebar_filters()

try:
    dq = load_data_quality_audit()
    audit_df = dq["audit_df"]
    s = dq["summary"]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Raw Orders (Untouched)", fmt_int(s["raw_orders_count"]), f"UTC Rows: {fmt_int(s['timestamps']['utc_rows'])}")
    with c2:
        render_kpi_card("Duplicates Removed", fmt_int(s["deduplication"]["extra_duplicate_rows_removed"]), f"Duplicate IDs: {fmt_int(s['deduplication']['duplicate_order_ids'])}")
    with c3:
        render_kpi_card("Test Orders Excluded", fmt_int(s["test_orders"]["test_rows_excluded"]), f"Raw Test Rows: {fmt_int(s['raw_test_rows_count'])}")
    with c4:
        render_kpi_card("Analytical Delivered Orders", fmt_int(s["analytics"]["analytical_delivered_orders"]), f"FK Status: {s['foreign_keys']['status']}")

    c5, c6, c7, c8 = st.columns(4)
    with c5:
        render_kpi_card("Cities Normalized", fmt_int(s["cities"]["transformed_rows"]), "13 variants -> 4 canonical")
    with c6:
        render_kpi_card("Refund Rows Linked", fmt_int(s["refunds"]["total_refund_rows"]), f"Orphans: {s['refunds']['orphan_refund_rows']}")
    with c7:
        render_kpi_card("Net GMV Reconciled", fmt_inr(s["reconciliation"]["pandas_net_gmv"]), f"DuckDB: {s['reconciliation']['status']}")
    with c8:
        render_kpi_card("Cancelled Orders Kept Separate", fmt_int(s["analytics"]["cancelled_orders_excluded_from_analytical"]), "Retained in cleaned_orders")

    waterfall_df = [
        {"stage": "1. Raw Orders", "rows": s["raw_orders_count"]},
        {"stage": "2. Post-Dedup", "rows": s["deduplication"]["final_rows"]},
        {"stage": "3. Non-Test", "rows": s["test_orders"]["final_non_test_rows"]},
        {"stage": "4. Cleaned Orders (Excl Refunds)", "rows": s["refunds"]["remaining_order_rows"]},
        {"stage": "5. Analytical (Delivered)", "rows": s["analytics"]["analytical_delivered_orders"]},
    ]
    fig_wf = px.bar(waterfall_df, x="stage", y="rows", text_auto=",", color_discrete_sequence=[COLORS["accent_cyan"]])
    st.plotly_chart(style_plotly(fig_wf, "Before-vs-After ETL Row Progression"), use_container_width=True)

    st.subheader("Detailed Data Quality Audit Table")
    st.dataframe(audit_df, use_container_width=True, hide_index=True)
except Exception as exc:
    st.error(f"Error loading Data Quality Center: {exc}")
