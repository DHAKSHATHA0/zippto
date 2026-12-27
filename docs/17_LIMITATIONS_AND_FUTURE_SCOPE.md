# 17. Limitations and Future Scope

## Current Limitations
1. **56-Day Post-Launch Window**: Limits long-horizon seasonality and holiday modeling in forecasting.
2. **Expired Historical Forecast Window**: `2026-11-23`–`2026-12-20` has ended relative to `2026-12-26`; explicitly flagged as a historical forecast in `06_Forecasting.py`.
3. **Missing Session / Funnel Logs**: App-open and cart-abandonment denominators are unavailable; RCT uses assigned users (`42,000`) as ITT denominator.
4. **Untested Causal Elasticities**: Fees above `₹25` (`₹30`, `₹35`) and MOV thresholds (`₹500–₹600`) are modeled as `Scenario Assumption`s, not causal RCT estimates.
5. **Prophet Package**: `prophet` was not installed in Python 3.13; `prophet_model.py` uses an additive linear trend + weekly Fourier harmonic GAM (`Ridge`).

## Future Scope & Experiments
- Run a **2×2 factorial pilot** in Bengaluru & Mumbai testing `₹25` vs `₹30` delivery fee and `00:00–02:00` vs `00:00–03:00` hours.
- Instrument app-session & cart-view events to measure true checkout funnel conversion under MOV thresholds.
- Add automated scheduled ETL + forecast refresh (cron/Airflow) feeding DuckDB.
