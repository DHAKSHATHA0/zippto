"""Modular forecasting models for Retail Demand Intelligence."""

import warnings
import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing


def _unconstrained_series(train_df: pd.DataFrame) -> np.ndarray:
    """
    Replace stockout-day zeros/drops with rolling median of non-stockout days
    so stockouts are never misread as zero demand.
    """
    y = train_df["net_units_sold"].to_numpy(dtype=float).copy()
    if "is_stockout_day" in train_df.columns:
        so = train_df["is_stockout_day"].astype(bool).to_numpy()
        if so.any() and (~so).any():
            fill_val = float(np.median(y[~so]))
            y[so] = np.maximum(y[so], fill_val)
    return y


def forecast_seasonal_naive(train_df: pd.DataFrame, horizon: int, season_len: int = 7) -> np.ndarray:
    y = _unconstrained_series(train_df)
    if len(y) < season_len:
        return np.full(horizon, float(np.mean(y)), dtype=float)
    last_season = y[-season_len:]
    reps = int(np.ceil(horizon / season_len))
    return np.maximum(0.0, np.tile(last_season, reps)[:horizon])


def forecast_moving_average(train_df: pd.DataFrame, horizon: int, window: int = 7) -> np.ndarray:
    y = _unconstrained_series(train_df)
    val = float(np.mean(y[-min(window, len(y)):]))
    return np.full(horizon, max(0.0, val), dtype=float)


def forecast_weighted_moving_average(train_df: pd.DataFrame, horizon: int, window: int = 7) -> np.ndarray:
    y = _unconstrained_series(train_df)
    tail = y[-min(window, len(y)):]
    weights = np.arange(1, len(tail) + 1, dtype=float)
    val = float(np.dot(tail, weights) / weights.sum())
    return np.full(horizon, max(0.0, val), dtype=float)


def forecast_exponential_smoothing(train_df: pd.DataFrame, horizon: int) -> np.ndarray:
    y = _unconstrained_series(train_df)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if len(y) >= 14:
            fit = ExponentialSmoothing(y, trend="add", damped_trend=True, seasonal="add", seasonal_periods=7).fit(optimized=True)
        else:
            fit = ExponentialSmoothing(y, trend="add").fit(optimized=True)
        preds = fit.forecast(horizon)
    return np.maximum(0.0, np.asarray(preds, dtype=float))


def forecast_xgboost_if_justified(train_df: pd.DataFrame, horizon: int) -> np.ndarray:
    """Recursive lag XGBoost used only when >= 28 training days are available."""
    from xgboost import XGBRegressor
    y = _unconstrained_series(train_df).tolist()
    dates = pd.to_datetime(train_df["date"]).tolist()
    X, target = [], []
    for i in range(7, len(y)):
        X.append([dates[i].dayofweek, y[i - 1], y[i - 7], float(np.mean(y[max(0, i - 7):i]))])
        target.append(y[i])
    model = XGBRegressor(n_estimators=50, max_depth=3, learning_rate=0.08, random_state=42, verbosity=0)
    model.fit(np.asarray(X, dtype=float), np.asarray(target, dtype=float))

    buf = list(y)
    last_dt = dates[-1]
    preds = []
    for step in range(1, horizon + 1):
        dt = last_dt + pd.Timedelta(days=step)
        row = np.asarray([[dt.dayofweek, buf[-1], buf[-7], float(np.mean(buf[-7:]))]], dtype=float)
        yh = max(0.0, float(model.predict(row)[0]))
        preds.append(yh)
        buf.append(yh)
    return np.asarray(preds, dtype=float)
