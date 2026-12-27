"""Four-week (28-day) demand forecasting at overall, city, and hourly levels."""

from typing import Tuple
import numpy as np
import pandas as pd

from src.forecasting.model_evaluation import MODEL_REGISTRY


def generate_four_week_forecasts(
    daily_df: pd.DataFrame,
    city_daily_df: pd.DataFrame,
    hourly_shares_df: pd.DataFrame,
    best_model_name: str,
    residual_std: float,
    horizon_days: int = 28,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Generate 28-day forecasts using the selected best model (trained on full 56-day history),
    with 80% and 95% prediction intervals, city disaggregation, hourly breakdown,
    and rider capacity estimates.
    """
    fn = MODEL_REGISTRY[best_model_name]
    preds = fn(daily_df, horizon=horizon_days)

    last_date = pd.to_datetime(daily_df["date"].max())
    future_dates = pd.date_range(start=last_date + pd.Timedelta(days=1), periods=horizon_days, freq="D")

    # Prediction interval widens modestly with sqrt(horizon_week)
    h_idx = np.arange(1, horizon_days + 1)
    scale = np.sqrt(1.0 + (h_idx - 1) / 28.0)
    ci95_half = 1.96 * residual_std * scale
    ci80_half = 1.2816 * residual_std * scale

    avg_aov = float(daily_df["night_aov"].mean())

    daily_fc = pd.DataFrame({
        "date": future_dates.strftime("%Y-%m-%d"),
        "forecast_week": ((h_idx - 1) // 7) + 1,
        "model": best_model_name,
        "predicted_night_orders": np.round(preds, 1),
        "ci80_low": np.round(np.maximum(0.0, preds - ci80_half), 1),
        "ci80_high": np.round(preds + ci80_half, 1),
        "ci95_low": np.round(np.maximum(0.0, preds - ci95_half), 1),
        "ci95_high": np.round(preds + ci95_half, 1),
        "expected_gmv_inr": np.round(preds * avg_aov, 2),
        # Peak-hour rider capacity assuming ~2.0 night orders/rider/hour during peak hour
        "est_riders_needed_night": np.ceil(preds * float(hourly_shares_df["share"].max()) / 2.0).astype(int),
    })

    # City-level forecast using city historical share + city-level model check
    city_totals = city_daily_df.groupby("city", as_index=False)["night_orders"].sum()
    city_totals["city_share"] = city_totals["night_orders"] / city_totals["night_orders"].sum()
    city_aov = (
        city_daily_df.groupby("city", as_index=False)
        .agg(tot_gmv=("night_gmv", "sum"), tot_ord=("night_orders", "sum"))
    )
    city_aov["city_aov"] = city_aov["tot_gmv"] / city_aov["tot_ord"]
    city_meta = city_totals.merge(city_aov[["city", "city_aov"]], on="city")

    city_rows = []
    for _, c in city_meta.iterrows():
        c_preds = preds * float(c["city_share"])
        city_rows.append(pd.DataFrame({
            "date": daily_fc["date"],
            "forecast_week": daily_fc["forecast_week"],
            "city": c["city"],
            "predicted_night_orders": np.round(c_preds, 1),
            "expected_gmv_inr": np.round(c_preds * float(c["city_aov"]), 2),
            "est_riders_needed_night": np.ceil(c_preds * float(hourly_shares_df["share"].max()) / 2.0).astype(int),
        }))
    city_fc = pd.concat(city_rows, ignore_index=True)

    # Hourly-level forecast (28 days x 4 night hours)
    hourly_rows = []
    for _, h in hourly_shares_df.iterrows():
        h_preds = preds * float(h["share"])
        hourly_rows.append(pd.DataFrame({
            "date": daily_fc["date"],
            "forecast_week": daily_fc["forecast_week"],
            "order_hour": int(h["order_hour"]),
            "predicted_night_orders": np.round(h_preds, 1),
            "est_riders_needed_hour": np.ceil(h_preds / 2.0).astype(int),
        }))
    hourly_fc = pd.concat(hourly_rows, ignore_index=True)

    return daily_fc, city_fc, hourly_fc
