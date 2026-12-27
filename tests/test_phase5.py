"""Automated tests for Phase 5 Customer Intelligence and Forecasting."""

import sys
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import PROCESSED_DIR
from src.forecasting.dataset_builder import build_forecasting_datasets
from src.forecasting.model_evaluation import evaluate_models_chronological


def test_customer_segments_reconcile_with_phase3():
    seg_p5 = pd.read_csv(PROCESSED_DIR / "customer_segments.csv").set_index("segment")
    feat = pd.read_csv(PROCESSED_DIR / "customer_features.csv")

    assert seg_p5["customers"].sum() == len(feat) == 37580
    assert int(seg_p5.loc["Day-Only", "customers"]) == 28612
    assert int(seg_p5.loc["Hybrid", "customers"]) == 7740
    assert int(seg_p5.loc["Night-Only", "customers"]) == 1228
    # Behavioral tiers must sum to total customers
    assert feat["night_frequency_tier"].isin(["Night Repeat", "Night Occasional", "No Night Orders"]).all()


def test_forecast_chronological_split_and_outputs():
    order_econ = pd.read_csv(PROCESSED_DIR / "order_economics.csv")
    fc_data = build_forecasting_datasets(order_econ)
    assert len(fc_data["daily"]) == 56

    eval_df, best_model, _ = evaluate_models_chronological(fc_data["daily"], test_days=14)
    assert len(eval_df) == 4
    assert eval_df["selected_best"].sum() == 1
    assert best_model in eval_df["model"].tolist()

    daily_fc = pd.read_csv(PROCESSED_DIR / "daily_forecast.csv")
    city_fc = pd.read_csv(PROCESSED_DIR / "city_forecast.csv")
    hourly_fc = pd.read_csv(PROCESSED_DIR / "hourly_forecast.csv")
    assert len(daily_fc) == 28
    assert len(city_fc) == 28 * 4
    assert len(hourly_fc) == 28 * 4
    assert (daily_fc["ci95_low"] <= daily_fc["predicted_night_orders"]).all()
    assert (daily_fc["predicted_night_orders"] <= daily_fc["ci95_high"]).all()
