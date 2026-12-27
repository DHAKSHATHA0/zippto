"""Holt-Winters Exponential Smoothing forecaster."""

import warnings
import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing


def forecast_exponential_smoothing(train_df: pd.DataFrame, horizon: int) -> np.ndarray:
    """
    Fit Holt-Winters Exponential Smoothing with additive weekly seasonality (period=7)
    on `train_df` and forecast `horizon` days ahead.
    """
    y = train_df["night_orders"].to_numpy(dtype=float)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if len(y) >= 14:
            model = ExponentialSmoothing(
                y,
                trend="add",
                damped_trend=True,
                seasonal="add",
                seasonal_periods=7,
            ).fit(optimized=True)
        else:
            model = ExponentialSmoothing(y, trend="add").fit(optimized=True)
        preds = model.forecast(horizon)
    return np.maximum(0.0, np.asarray(preds, dtype=float))
