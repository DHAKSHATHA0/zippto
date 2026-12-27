"""Chronological time-series cross-validation and model evaluation."""

from typing import Dict, List, Tuple
import numpy as np
import pandas as pd

from src.forecasting.exponential_smoothing import forecast_exponential_smoothing
from src.forecasting.moving_average import forecast_moving_average
from src.forecasting.prophet_model import forecast_prophet_style
from src.forecasting.xgboost_model import forecast_xgboost

MODEL_REGISTRY = {
    "Moving Average (14d DoW)": forecast_moving_average,
    "Exponential Smoothing (Holt-Winters)": forecast_exponential_smoothing,
    "Prophet-Style Fourier GAM": forecast_prophet_style,
    "XGBoost (Recursive Lag)": forecast_xgboost,
}


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict:
    """Compute MAE, RMSE, MAPE, and Forecast Bias (mean(pred - true))."""
    err = y_pred - y_true
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    nonzero = y_true != 0
    mape = float(np.mean(np.abs(err[nonzero] / y_true[nonzero])) * 100.0) if nonzero.any() else 0.0
    bias = float(np.mean(err))
    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "mape_pct": round(mape, 2),
        "bias": round(bias, 2),
    }


def evaluate_models_chronological(daily_df: pd.DataFrame, test_days: int = 14) -> Tuple[pd.DataFrame, str, float]:
    """
    Evaluate all 4 forecasting models on a strict chronological holdout
    (first N - test_days for training, last test_days for out-of-sample testing).
    Returns (evaluation_df, best_model_name, best_residual_std).
    """
    df = daily_df.sort_values("date").reset_index(drop=True)
    if len(df) <= test_days + 14:
        raise ValueError("Insufficient history for chronological split.")

    train_df = df.iloc[:-test_days].copy()
    test_df = df.iloc[-test_days:].copy()
    y_true = test_df["night_orders"].to_numpy(dtype=float)

    rows: List[Dict] = []
    best_name = None
    best_rmse = float("inf")
    best_resid_std = 0.0

    for name, fn in MODEL_REGISTRY.items():
        y_pred = fn(train_df, horizon=test_days)
        m = compute_metrics(y_true, y_pred)
        resid_std = float(np.std(y_true - y_pred, ddof=1))
        rows.append({
            "model": name,
            "train_days": len(train_df),
            "test_days": len(test_df),
            **m,
            "residual_std": round(resid_std, 2),
        })
        if m["rmse"] < best_rmse:
            best_rmse = m["rmse"]
            best_name = name
            best_resid_std = resid_std

    eval_df = pd.DataFrame(rows).sort_values("rmse").reset_index(drop=True)
    eval_df["selected_best"] = eval_df["model"] == best_name
    return eval_df, best_name, best_resid_std
