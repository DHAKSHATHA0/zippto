# 12. Dashboard Guide

Entry point: [`app/app.py`](../app/app.py) | Pages: [`app/pages/`](../app/pages/) | Core: `config.py`, `data_loader.py`, `filters.py`, `components.py`, `formatters.py`.

## Launch Command
```powershell
streamlit run app/app.py --server.port 8501
```

## Shared Filters (`app/filters.py`)
`st.session_state` persists `Cities`, `Week Range (1–16)`, `Day/Night Band`, `Hour of Day (0–23)`, `Experiment Group`, and `Customer Segment` (Page 4).

## 9 Dashboard Pages
1. **`01_Executive_Overview.py`**: 8 dynamic KPIs (orders, net GMV, AOV, overall CM, night CM, night CM/order, night share, repeat rate), daily orders/GMV trends, city night CM, hourly demand, executive insights.
2. **`02_Night_Operations.py`**: Night vs Day SLA/refunds/AOV, hourly orders & CM charts, night-hour table (`00:00–01:59` = 71.8% of night orders).
3. **`03_City_Performance.py`**: 4-city comparison, weakest-city alert (`Hyderabad -₹54.67/order`), city-vs-hour demand heatmap.
4. **`04_Customer_Intelligence.py`**: Mutually exclusive segments (`Day-Only`, `Hybrid`, `Night-Only`), separate night repeat tiers, cohort retention curves, descriptive vs. causal spillover table.
5. **`05_Experiment_Analysis.py`**: ITT primary lift (`+14.86%`, `p=1.66e-10`), SRM & pre-experiment balance, weekly novelty decay chart, variable CM loss (`-₹12.73/user`).
6. **`06_Forecasting.py`**: Explicit freshness banner (`check_forecast_freshness()`) flagging `2026-11-23`–`2026-12-20` as **Historical Forecast**, 28-day prediction interval chart, model evaluation table, and live **Regenerate Forecast** button.
7. **`07_NightOps_Simulator.py`**: Interactive controls wired directly to `src/nightops/scenario_engine.py`, live delta vs. baseline, disclosed assumptions, and 15-scenario comparison chart.
8. **`08_Ask_Zippto.py`**: Chat interface wired to `AskZipptoAssistant` with quick-question buttons, read-only SQL expander, and supporting DataFrames.
9. **`09_Data_Quality.py`**: Raw-to-analytical waterfall, Phase 2 audit table, FK & DuckDB reconciliation.
