"""Automated tests for Phase 4 Unit Economics and Experimentation engines."""

import sys
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import PROCESSED_DIR, RAW_FILES
from src.unit_economics.cost_allocation import build_store_night_calendar
from src.unit_economics.revenue import compute_order_revenue


def test_order_revenue_and_refund_no_double_count():
    df = pd.DataFrame([
        {"gmv": 500.0, "discount": 50.0, "delivery_fee": 15.0, "refunded_gmv_inr": 100.0},
    ])
    out = compute_order_revenue(df, gross_margin_rate=0.22)
    # 0.22 * (500 - 50) = 99.0; + 15.0 = 114.0; - 0.22 * 100 = 92.0
    assert abs(out.loc[0, "goods_gross_profit"] - 99.0) < 1e-6
    assert abs(out.loc[0, "net_revenue_contribution"] - 92.0) < 1e-6


def test_zero_order_store_night_handled_safely():
    stores = pd.DataFrame([
        {"store_id": "S1", "city": "Bengaluru", "night_enabled": True},
        {"store_id": "S2", "city": "Bengaluru", "night_enabled": False},
    ])
    orders = pd.DataFrame([
        {"order_id": "O1", "store_id": "S1", "order_date": "2026-09-28"},
    ])
    cal = build_store_night_calendar(stores, orders, start_date="2026-09-28", end_date="2026-09-29", night_store_cost=2300.0)
    assert len(cal) == 2
    assert cal.loc[cal["order_date"] == "2026-09-28", "allocated_cost_per_order_inr"].iloc[0] == 2300.0
    assert cal.loc[cal["order_date"] == "2026-09-29", "allocated_cost_per_order_inr"].iloc[0] == 0.0
    assert bool(cal.loc[cal["order_date"] == "2026-09-29", "is_zero_order_night"].iloc[0]) is True


def test_phase4_outputs_reconcile_with_phase3():
    city_econ = pd.read_csv(PROCESSED_DIR / "city_economics.csv")
    city_p3 = pd.read_csv(PROCESSED_DIR / "city_profitability.csv")
    assert len(city_econ) == len(city_p3)
    assert abs(city_econ["contribution_margin_inr"].sum() - city_p3["contribution_margin_inr"].sum()) < 1.0

    user_metrics = pd.read_csv(PROCESSED_DIR / "experiment_user_metrics.csv")
    exp_raw = pd.read_csv(RAW_FILES["experiment_assignment"])
    assert len(user_metrics) == len(exp_raw) == 42000

    stat_res = pd.read_csv(PROCESSED_DIR / "experiment_statistical_results.csv")
    primary = stat_res[stat_res["metric"].str.contains("Primary")].iloc[0]
    assert abs(primary["rel_lift_pct"] - 14.86) < 0.05
    assert primary["p_value"] < 0.001
