"""Automated tests for Phase 6 NightOps Decision Simulator (all 12 mandatory checks)."""

import sys
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import PROCESSED_DIR, RAW_FILES
from src.nightops.operating_strategy import apply_operating_strategy
from src.nightops.scenario_config import ScenarioConfig
from src.nightops.scenario_engine import prepare_base_night_orders, run_scenario


def _load_fixtures():
    order_econ = pd.read_csv(PROCESSED_DIR / "order_economics.csv")
    cust_feat = pd.read_csv(PROCESSED_DIR / "customer_features.csv")
    stores = pd.read_csv(RAW_FILES["stores"])
    base_night = prepare_base_night_orders(order_econ, cust_feat)
    return base_night, stores


def test_01_baseline_reconciles_with_phase4():
    base_night, stores = _load_fixtures()
    city_p4 = pd.read_csv(PROCESSED_DIR / "city_economics.csv")
    p4_night = city_p4[city_p4["day_night"] == "Night"]

    res = run_scenario(ScenarioConfig(name="Baseline"), base_night, stores)
    s = res["summary"]
    assert int(s["orders"]) == int(p4_night["orders"].sum()) == 29343
    assert abs(s["contribution_margin_inr"] - float(p4_night["contribution_margin_inr"].sum())) < 1.0
    assert abs(s["net_revenue_inr"] - float(p4_night["net_revenue_contribution_inr"].sum())) < 1.0


def test_02_no_duplicate_refund_deductions():
    base_night, stores = _load_fixtures()
    res = run_scenario(ScenarioConfig(name="Baseline"), base_night, stores)
    expected_refund_impact = round(0.22 * float(base_night["refunded_gmv_inr"].sum()), 2)
    assert abs(res["summary"]["refund_impact_inr"] - expected_refund_impact) < 1.0


def test_03_zero_order_store_nights_incur_fixed_cost():
    base_night, stores = _load_fixtures()
    empty_orders = base_night.iloc[0:0].copy()
    cfg = ScenarioConfig(name="EmptyOrders", cities=["Bengaluru"])
    _, store_cal, meta = apply_operating_strategy(empty_orders, stores, cfg, n_nights_full=56)
    assert len(store_cal) == 4
    assert meta["total_fixed_store_cost_inr"] == 4 * 56 * 2300.0


def test_04_closed_stores_incur_no_cost():
    base_night, stores = _load_fixtures()
    cfg = ScenarioConfig(name="TwoStoresPerCity", cities=["Bengaluru"], stores_per_city=2)
    _, store_cal, meta = apply_operating_strategy(base_night, stores, cfg, n_nights_full=56)
    assert len(store_cal) == 2
    assert meta["total_fixed_store_cost_inr"] == 2 * 56 * 2300.0


def test_05_shorter_hours_demand_and_cost():
    base_night, stores = _load_fixtures()
    cfg = ScenarioConfig(name="ShortHours", operating_hours=[0, 1])
    res = run_scenario(cfg, base_night, stores)
    expected_orders = int(base_night["order_hour"].isin([0, 1]).sum())
    assert int(res["summary"]["orders"]) == expected_orders
    assert res["summary"]["fixed_cost_inr"] == 16 * 56 * 2300.0 * 0.5


def test_06_city_specific_excludes_non_operating_cities():
    base_night, stores = _load_fixtures()
    cfg = ScenarioConfig(name="BLR_Only", cities=["Bengaluru"])
    res = run_scenario(cfg, base_night, stores)
    assert set(res["city_df"]["city"].unique()) == {"Bengaluru"}
    assert int(res["summary"]["orders"]) == int((base_night["city"] == "Bengaluru").sum())


def test_07_delivery_fee_changes_affect_revenue_and_demand():
    base_night, stores = _load_fixtures()
    res_free = run_scenario(ScenarioConfig(name="Free", delivery_fee_mode="free_all"), base_night, stores)
    res_30 = run_scenario(ScenarioConfig(name="Fee30", delivery_fee_mode="flat", flat_delivery_fee_inr=30.0), base_night, stores)
    assert res_free["summary"]["delivery_fee_inr"] == 0.0
    assert res_free["summary"]["orders"] > 29343
    assert res_30["summary"]["orders"] < 29343
    assert res_30["summary"]["delivery_fee_inr"] > 0


def test_08_mov_uses_documented_model_not_automatic_100pct_retention():
    base_night, stores = _load_fixtures()
    res_mov = run_scenario(ScenarioConfig(name="MOV600", mov_threshold_inr=600.0, assumption_case="base"), base_night, stores)
    assert res_mov["summary"]["orders"] < 29343
    assert any(a["evidence_type"] == "Scenario Assumption" for a in res_mov["assumptions"])


def test_09_rider_capacity_shortages_detected():
    base_night, stores = _load_fixtures()
    cfg = ScenarioConfig(name="LowCap", available_riders_per_city_hour=1, rider_orders_per_hour=1.0)
    res = run_scenario(cfg, base_night, stores)
    assert res["summary"]["capacity_shortages"] > 0


def test_10_11_12_consistency_reconciliation_and_assumption_cases():
    base_night, stores = _load_fixtures()
    res = run_scenario(ScenarioConfig(name="Check"), base_night, stores)
    assert res["summary"]["orders"] >= 0
    assert abs(res["city_df"]["contribution_margin_inr"].sum() - res["summary"]["contribution_margin_inr"]) < 1.0
    assert abs(res["hourly_df"]["contribution_margin_inr"].sum() - res["summary"]["contribution_margin_inr"]) < 1.0

    sens = pd.read_csv(PROCESSED_DIR / "scenario_sensitivity.csv")
    mov_rows = sens[sens["lever"] == "MOV Retention & AOV Uplift"].set_index("case")
    assert mov_rows.loc["conservative", "contribution_margin_inr"] < mov_rows.loc["base", "contribution_margin_inr"]
    assert mov_rows.loc["base", "contribution_margin_inr"] < mov_rows.loc["optimistic", "contribution_margin_inr"]
