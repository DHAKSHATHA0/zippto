"""Recursive autoregressive XGBoost forecaster (strictly leakage-free)."""

import numpy as np
import pandas as pd
from xgboost import XGBRegressor


def _build_lag_row(history: list, dt: pd.Timestamp) -> list:
    lag_1 = history[-1]
    lag_7 = history[-7] if len(history) >= 7 else history[0]
    roll_7 = float(np.mean(history[-7:]))
    roll_std_7 = float(np.std(history[-7:])) if len(history) >= 2 else 0.0
    dow = dt.dayofweek
    is_weekend = 1 if dow >= 4 else 0
    return [dow, is_weekend, lag_1, lag_7, roll_7, roll_std_7]


def forecast_xgboost(train_df: pd.DataFrame, horizon: int) -> np.ndarray:
    """
    Train XGBRegressor on lagged and calendar features from `train_df`,
    then forecast `horizon` steps ahead recursively without future leakage.
    """
    df = train_df.sort_values("date").reset_index(drop=True)
    y_hist = df["night_orders"].to_numpy(dtype=float).tolist()
    dates = pd.to_datetime(df["date"]).tolist()

    X_rows, y_rows = [], []
    for i in range(7, len(y_hist)):
        X_rows.append(_build_lag_row(y_hist[:i], dates[i]))
        y_rows.append(y_hist[i])

    model = XGBRegressor(
        n_estimators=80,
        max_depth=3,
        learning_rate=0.05,
        subsample=0.9,
        random_state=42,
        verbosity=0,
    )
    model.fit(np.asarray(X_rows, dtype=float), np.asarray(y_rows, dtype=float))

    # Recursive multi-step forecast
    buf = list(y_hist)
    last_date = dates[-1]
    preds = []
    for step in range(1, horizon + 1):
        dt = last_date + pd.Timedelta(days=step)
        x_next = np.asarray([_build_lag_row(buf, dt)], dtype=float)
        y_hat = max(0.0, float(model.predict(x_next)[0]))
        preds.append(y_hat)
        buf.append(y_hat)

    return np.asarray(preds, dtype=float)
