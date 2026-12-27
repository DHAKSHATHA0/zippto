"""Chronological out-of-sample evaluation (MAE, RMSE, WAPE, MAPE, Bias)."""

from typing import Dict, List, Tuple
import numpy as np
import pandas as pd

from src.demand_intelligence.models import (
    forecast_exponential_smoothing,
    forecast_moving_average,
    forecast_seasonal_naive,
    forecast_weighted_moving_average,
    forecast_xgboost_if_justified,
)


def compute_accuracy_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict:
    err = y_pred - y_true
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    sum_true = float(np.sum(np.abs(y_true)))
    wape = (float(np.sum(np.abs(err))) / sum_true * 100.0) if sum_true > 0 else 0.0
    nz = y_true != 0
    mape = (float(np.mean(np.abs(err[nz] / y_true[nz]))) * 100.0) if nz.any() else None
    bias = float(np.mean(err))
    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "wape_pct": round(wape, 2),
        "mape_pct": round(mape, 2) if mape is not None else None,
        "bias": round(bias, 2),
    }


def evaluate_demand_models(daily_df: pd.DataFrame, test_days: int = 7) -> Tuple[List[Dict], str, float]:
    """
    Evaluate candidate models on strict chronological holdout.
    XGBoost is only included when training length >= 28 days.
    """
    df = daily_df.sort_values("date").reset_index(drop=True)
    test_days = min(test_days, max(3, len(df) // 4))
    train_df = df.iloc[:-test_days].copy()
    test_df = df.iloc[-test_days:].copy()
    y_true = test_df["net_units_sold"].to_numpy(dtype=float)

    candidates = {
        "Seasonal Naive (7d)": forecast_seasonal_naive,
        "Moving Average (7d)": forecast_moving_average,
        "Weighted Moving Average (7d)": forecast_weighted_moving_average,
        "Exponential Smoothing": forecast_exponential_smoothing,
    }
    if len(train_df) >= 28:
        candidates["XGBoost (Recursive Lag)"] = forecast_xgboost_if_justified

    results: List[Dict] = []
    best_name, best_rmse, best_std = None, float("inf"), 0.0
    for name, fn in candidates.items():
        y_pred = fn(train_df, horizon=len(test_df))
        m = compute_accuracy_metrics(y_true, y_pred)
        r_std = float(np.std(y_true - y_pred, ddof=1)) if len(y_true) > 1 else 0.0
        results.append({"model": name, "train_days": len(train_df), "test_days": len(test_df), **m})
        if m["rmse"] < best_rmse:
            best_rmse = m["rmse"]
            best_name = name
            best_std = r_std

    for r in results:
        r["selected_best"] = r["model"] == best_name
    results.sort(key=lambda x: x["rmse"])
    return results, best_name, best_std
