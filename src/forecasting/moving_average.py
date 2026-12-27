"""Trailing Moving Average & Day-of-Week Seasonal Moving Average forecaster."""

import numpy as np
import pandas as pd


def forecast_moving_average(train_df: pd.DataFrame, horizon: int, window: int = 14) -> np.ndarray:
    """
    Forecast `horizon` days ahead using trailing day-of-week-aware moving average
    computed strictly from `train_df` (no future leakage).
    """
    hist = train_df.copy()
    hist["dow"] = pd.to_datetime(hist["date"]).dt.dayofweek
    recent = hist.tail(max(window, 14))
    dow_means = recent.groupby("dow")["night_orders"].mean().to_dict()
    overall_mean = float(recent["night_orders"].mean())

    last_date = pd.to_datetime(hist["date"].max())
    future_dates = pd.date_range(start=last_date + pd.Timedelta(days=1), periods=horizon, freq="D")
    preds = np.array([dow_means.get(d.dayofweek, overall_mean) for d in future_dates], dtype=float)
    return np.maximum(0.0, preds)
