"""Additive trend + weekly Fourier seasonality (Prophet-style GAM) forecaster."""

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge


def _make_features(dates: pd.Series, t0: pd.Timestamp) -> np.ndarray:
    t = (pd.to_datetime(dates) - t0).dt.days.to_numpy(dtype=float)
    feats = [t]
    for k in [1, 2, 3]:
        feats.append(np.sin(2.0 * np.pi * k * t / 7.0))
        feats.append(np.cos(2.0 * np.pi * k * t / 7.0))
    return np.column_stack(feats)


def forecast_prophet_style(train_df: pd.DataFrame, horizon: int) -> np.ndarray:
    """
    Prophet-style additive decomposition (linear trend + weekly Fourier harmonics,
    Ridge-regularized) fit strictly on `train_df`.
    """
    t0 = pd.to_datetime(train_df["date"].min())
    X_train = _make_features(train_df["date"], t0)
    y_train = train_df["night_orders"].to_numpy(dtype=float)

    model = Ridge(alpha=5.0)
    model.fit(X_train, y_train)

    last_date = pd.to_datetime(train_df["date"].max())
    future_dates = pd.Series(pd.date_range(start=last_date + pd.Timedelta(days=1), periods=horizon, freq="D"))
    X_future = _make_features(future_dates, t0)
    preds = model.predict(X_future)
    return np.maximum(0.0, np.asarray(preds, dtype=float))
