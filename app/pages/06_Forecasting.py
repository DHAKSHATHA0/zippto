"""Page 6: Forecasting (with explicit freshness check)."""

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
APP_DIR = BASE_DIR / "app"
sys.path = [p for p in sys.path if Path(p).resolve() != APP_DIR]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import plotly.graph_objects as go
import plotly.express as px
import streamlit as st

from app.components import render_page_header, render_kpi_card, style_plotly
from app.config import COLORS, CUSTOM_CSS, check_forecast_freshness
from app.data_loader import load_forecast_tables
from app.filters import render_sidebar_filters
from app.formatters import fmt_inr, fmt_int
from src.forecasting.profitability_forecast import run_phase5

render_page_header("Four-Week Demand & Profitability Forecasting", "Chronological Out-of-Sample Evaluation, Prediction Intervals & Rider Capacity", active_page="06_Forecasting.py", badge="HISTORICAL FORECAST", badge_tone="amber")

filters = render_sidebar_filters()

try:
    fc = load_forecast_tables()
    daily = fc["daily"]
    city = fc["city"]
    hourly = fc["hourly"]
    eval_df = fc["evaluation"]
    prof = fc["profitability"]

    fresh = check_forecast_freshness(daily["date"].max())
    if fresh["is_historical"]:
        st.warning(
            f"**{fresh['status_label']}**: This forecast covers `{daily['date'].min()}` to `{daily['date'].max()}` "
            f"(ended {fresh['days_since_end']} days ago relative to `{fresh['reference_date']}`). "
            "It is displayed as a **historical model forecast**, not an upcoming live forecast."
        )
    else:
        st.success(f"**{fresh['status_label']}**: Covers `{daily['date'].min()}` to `{daily['date'].max()}`.")

    if st.button("Regenerate Forecast from Latest Cleaned Data"):
        with st.spinner("Running chronological CV and regenerating 4-week forecast..."):
            run_phase5()
            st.cache_data.clear()
        st.success("Forecast regenerated from latest cleaned data.")
        st.rerun()

    best = eval_df[eval_df["selected_best"]].iloc[0]
    base_prof = prof.iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("4-Week Predicted Night Orders", fmt_int(daily["predicted_night_orders"].sum()), f"Model: {best['model']}")
    with c2:
        render_kpi_card("Expected 4-Week GMV", fmt_inr(daily["expected_gmv_inr"].sum()), f"MAPE: {best['mape_pct']:.2f}% | RMSE: {best['rmse']:.2f}")
    with c3:
        render_kpi_card("Baseline Expected 4W CM", fmt_inr(base_prof["expected_contribution_margin_inr"]), f"{fmt_inr(base_prof['expected_cm_per_order_inr'], 2)}/order", negative=base_prof["expected_contribution_margin_inr"] < 0)
    with c4:
        render_kpi_card("Peak Night Riders Needed", fmt_int(daily["est_riders_needed_night"].max()), "All 4 cities combined (peak hour)")

    # Forecast plot with 95% PI
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=daily["date"], y=daily["ci95_high"], mode="lines", line=dict(width=0), showlegend=False))
    fig.add_trace(go.Scatter(x=daily["date"], y=daily["ci95_low"], mode="lines", line=dict(width=0),
                             fill="tonexty", fillcolor="rgba(58, 134, 255, 0.18)", name="95% Prediction Interval"))
    fig.add_trace(go.Scatter(x=daily["date"], y=daily["predicted_night_orders"], mode="lines+markers",
                             line=dict(color=COLORS["accent_cyan"], width=2.5), name="Predicted Orders"))
    st.plotly_chart(style_plotly(fig, "28-Day Night Order Forecast with 95% Prediction Interval"), use_container_width=True)

    col1, col2 = st.columns(2)
    with col1:
        city_f = city[city["city"].isin(filters["cities"])].groupby("city", as_index=False).agg(
            predicted_orders=("predicted_night_orders", "sum"),
            peak_riders=("est_riders_needed_night", "max"),
        )
        fig_c = px.bar(city_f, x="city", y="predicted_orders", text_auto=".0f", color_discrete_sequence=[COLORS["accent_teal"]])
        st.plotly_chart(style_plotly(fig_c, "4-Week Predicted Night Orders by City"), use_container_width=True)
    with col2:
        hr_f = hourly.groupby("order_hour", as_index=False)["predicted_night_orders"].sum()
        fig_h = px.bar(hr_f, x="order_hour", y="predicted_night_orders", text_auto=".0f", color_discrete_sequence=[COLORS["accent_amber"]])
        st.plotly_chart(style_plotly(fig_h, "4-Week Predicted Night Orders by Hour"), use_container_width=True)

    st.subheader("Chronological Model Evaluation (Train: 42d | Test: 14d)")
    st.dataframe(eval_df, use_container_width=True, hide_index=True)

    st.subheader("Four-Week Profitability Forecast Scenarios (Model Forecasts — Not Actuals)")
    st.dataframe(prof, use_container_width=True, hide_index=True)
except Exception as exc:
    st.error(f"Error loading Forecasting page: {exc}")
