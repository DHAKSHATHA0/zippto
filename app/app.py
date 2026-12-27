"""Main Streamlit entry point for Zippto NightOps Intelligence."""

import sys
from pathlib import Path
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
BASE_DIR = APP_DIR.parent
sys.path = [p for p in sys.path if Path(p).resolve() != APP_DIR]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app.components import render_insight_panel, render_kpi_card, render_page_header
from app.config import APP_SUBTITLE, APP_TITLE
from app.data_loader import query_duckdb_view
from app.filters import render_sidebar_filters
from app.formatters import fmt_inr, fmt_int, fmt_pct
from app.components import render_kpi_card

st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)
render_page_header(APP_TITLE, APP_SUBTITLE, active_page="app.py", badge="ENTERPRISE BI", badge_tone="teal")

render_sidebar_filters()

render_insight_panel(
    "Welcome to Zippto 2.0",
    "Use the grouped sidebar navigation to manage your retail workspaces, onboard CSV datasets, "
    "run <b>Profit Leak Radar</b>, <b>Demand & Stockout Intelligence</b>, and <b>AI Action Center</b>, "
    "or explore the audited <b>Zippto Night Owl</b> demonstration case study.",
    tone="info",
)

try:
    kpis = query_duckdb_view("v_executive_kpis").iloc[0]
    nd = query_duckdb_view("v_night_day_comparison").set_index("day_night")
    rep = query_duckdb_view("v_night_repeat_rate").iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Delivered Orders (16W)", fmt_int(kpis["total_delivered_orders_16w"]), f"Since Launch: {fmt_int(kpis['orders_since_launch'])}")
    with c2:
        render_kpi_card("Net GMV (Since Launch)", fmt_inr(kpis["net_gmv_since_launch_inr"]), f"AOV: {fmt_inr(kpis['aov_since_launch_inr'], 2)}")
    with c3:
        night_cm = float(nd.loc["Night", "contribution_margin_inr"])
        render_kpi_card("Night Contribution Margin", fmt_inr(night_cm), f"{fmt_inr(nd.loc['Night', 'contribution_margin_per_order_inr'], 2)}/order", negative=night_cm < 0)
    with c4:
        render_kpi_card("Night Share & Repeat Rate", fmt_pct(kpis["night_share_pct"]), f"Repeat: {fmt_pct(rep['night_repeat_rate_pct'])}")
except Exception as exc:
    st.error(f"Could not load executive summary from DuckDB: {exc}")
