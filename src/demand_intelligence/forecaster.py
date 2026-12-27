"""End-to-end tenant demand forecaster with readiness gate and uncertainty bounds."""

from datetime import date, datetime, timezone
from typing import Dict, Optional
import numpy as np
import pandas as pd

from src.demand_intelligence.aggregation import aggregate_demand
from src.demand_intelligence.evaluation import evaluate_demand_models
from src.demand_intelligence.models import (
    forecast_exponential_smoothing,
    forecast_moving_average,
    forecast_seasonal_naive,
    forecast_weighted_moving_average,
    forecast_xgboost_if_justified,
)
from src.demand_intelligence.readiness import assess_demand_readiness

MODEL_FN = {
    "Seasonal Naive (7d)": forecast_seasonal_naive,
    "Moving Average (7d)": forecast_moving_average,
    "Weighted Moving Average (7d)": forecast_weighted_moving_average,
    "Exponential Smoothing": forecast_exponential_smoothing,
    "XGBoost (Recursive Lag)": forecast_xgboost_if_justified,
}


def generate_tenant_demand_forecast(
    tx_df: pd.DataFrame,
    inv_df: pd.DataFrame = None,
    horizon_days: int = 14,
    store_id: Optional[str] = None,
    product_id: Optional[str] = None,
    category: Optional[str] = None,
    expected_currency: str = "INR",
    expected_timezone: str = "Asia/Kolkata",
) -> Dict:
    """Assess readiness, evaluate models chronologically, and produce forecast with bounds."""
    work = tx_df.copy()
    if store_id and not work.empty and "store_id" in work.columns:
        work = work[work["store_id"] == store_id]
    if product_id and not work.empty and "product_id" in work.columns:
        work = work[work["product_id"] == product_id]
    if category and not work.empty and "category" in work.columns:
        work = work[work["category"] == category]

    readiness = assess_demand_readiness(work, inv_df, expected_currency, expected_timezone)
    if not readiness["is_ready"]:
        return {
            "status": "BLOCKED_INSUFFICIENT_DATA",
            "readiness": readiness,
            "model_used": None,
            "evaluation": [],
            "forecast": [],
        }

    daily = aggregate_demand(work, inv_df, group_cols=[], freq="D")
    eval_rows, best_model, resid_std = evaluate_demand_models(daily)

    fn = MODEL_FN[best_model]
    preds = fn(daily, horizon=horizon_days)
    last_dt = pd.to_datetime(daily["date"].max())
    future_dates = pd.date_range(last_dt + pd.Timedelta(days=1), periods=horizon_days, freq="D")

    fc_end = future_dates[-1].date()
    is_historical = fc_end < date.today()
    gen_ts = datetime.now(timezone.utc).isoformat()

    fc_rows = []
    for idx, (dt, yh) in enumerate(zip(future_dates, preds), start=1):
        half_width = 1.96 * resid_std * np.sqrt(1.0 + (idx - 1) / max(1, horizon_days))
        fc_rows.append({
            "forecast_date": dt.strftime("%Y-%m-%d"),
            "predicted_units": round(float(yh), 2),
            "lower_bound": round(max(0.0, float(yh) - half_width), 2),
            "upper_bound": round(float(yh) + half_width, 2),
        })

    return {
        "status": "OK",
        "readiness": readiness,
        "model_used": best_model,
        "training_window": readiness["date_range"],
        "forecast_horizon_days": horizon_days,
        "is_historical_forecast": is_historical,
        "generated_at": gen_ts,
        "evaluation": eval_rows,
        "forecast": fc_rows,
    }
