# 09. Demand Forecasting

Modules: [`src/forecasting/`](../src/forecasting/) (`dataset_builder.py`, `moving_average.py`, `exponential_smoothing.py`, `prophet_model.py`, `xgboost_model.py`, `model_evaluation.py`, `demand_forecast.py`, `profitability_forecast.py`).

> **Freshness Notice:** The generated 28-day forecast covers **2026-11-23 to 2026-12-20**. Relative to `2026-12-26`, this window has ended and is strictly a **historical forecast output**, not an upcoming live forecast.

## 1. Chronological Validation (Zero Data Leakage)
- Post-launch daily series (`56` days: `2026-09-28` to `2026-11-22`) is split chronologically: **first 42 days train**, **last 14 days out-of-sample test** (`2026-11-09` to `2026-11-22`).
- Recursive lag features in XGBoost (`lag_1`, `lag_7`, `rolling_mean_7`, `rolling_std_7`) use only past predictions at each step.

## 2. Out-of-Sample Model Evaluation

| Model | MAE | RMSE | MAPE | Bias | Residual Std | Selected |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| **Moving Average (14d DoW)** | **14.00** | **18.55** | **2.82%** | +5.00 | 18.53 | **Yes** |
| **Exponential Smoothing (Holt-Winters)** | 15.49 | 20.27 | 3.12% | +1.36 | 20.99 | No |
| **XGBoost (Recursive Lag)** | 15.70 | 20.88 | 3.18% | +10.22 | 18.90 | No |
| **Prophet-Style Fourier GAM (`Ridge`)** | 23.09 | 26.56 | 4.52% | -17.88 | 20.37 | No |

*Why Moving Average won:* With only 42 training days and decaying launch-week novelty, a 14-day day-of-week trailing average adapts cleanly to the post-novelty steady state without overfitting.

## 3. Historical 4-Week Forecast Summary (`14,210.0` Orders, `2026-11-23`–`2026-12-20`)
- **City Demand & Peak Riders/Night**: Bengaluru `4,876.8` orders (`38` riders), Mumbai `4,344.8` (`34`), Gurugram `2,537.2` (`20`), Hyderabad `2,450.4` (`20`).
- **Profitability Forecast**: Baseline `-₹378,614.64` CM (`-₹26.64/order`); Flat ₹30 Fee `-₹116,834.03`; MOV ₹600 `+₹11,922.85`; Bengaluru+Mumbai Only `-₹92,204.79`.
