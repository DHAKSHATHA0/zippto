"""Phase 5 forecast retrieval tools for Ask Zippto."""

from typing import Dict
import pandas as pd

from config.settings import PROCESSED_DIR


def get_forecast_context() -> Dict:
    """Load Phase 5 4-week demand, city, evaluation, and profitability forecast tables."""
    daily_fc = pd.read_csv(PROCESSED_DIR / "daily_forecast.csv")
    city_fc = pd.read_csv(PROCESSED_DIR / "city_forecast.csv")
    eval_df = pd.read_csv(PROCESSED_DIR / "forecast_evaluation.csv")
    prof_fc = pd.read_csv(PROCESSED_DIR / "profitability_forecast.csv")

    city_summary = (
        city_fc.groupby("city", as_index=False)
        .agg(
            predicted_4w_orders=("predicted_night_orders", "sum"),
            expected_4w_gmv_inr=("expected_gmv_inr", "sum"),
            peak_riders_needed_night=("est_riders_needed_night", "max"),
        )
        .sort_values("predicted_4w_orders", ascending=False)
        .reset_index(drop=True)
    )
    city_summary["predicted_4w_orders"] = city_summary["predicted_4w_orders"].round(1)
    city_summary["expected_4w_gmv_inr"] = city_summary["expected_4w_gmv_inr"].round(2)

    best_row = eval_df[eval_df["selected_best"]].iloc[0].to_dict()
    return {
        "forecast_period": f"{daily_fc['date'].min()} to {daily_fc['date'].max()} (28 days)",
        "total_predicted_orders": round(float(daily_fc["predicted_night_orders"].sum()), 1),
        "total_expected_gmv_inr": round(float(daily_fc["expected_gmv_inr"].sum()), 2),
        "best_model": best_row,
        "city_summary": city_summary,
        "profitability_forecast": prof_fc,
    }
