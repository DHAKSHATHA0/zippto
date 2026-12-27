"""Phase 6 Orchestrator: Run all NightOps scenarios, reconcile baseline, export CSVs & report."""

import sys
from pathlib import Path
from typing import List

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import PROCESSED_DIR, RAW_FILES, REPORTS_DIR
from src.analytics.database import load_cost_params
from src.nightops.scenario_comparison import build_comparison_table
from src.nightops.scenario_config import ScenarioConfig
from src.nightops.scenario_engine import prepare_base_night_orders, run_scenario
from src.nightops.sensitivity import run_nightops_sensitivity


def get_standard_scenarios() -> List[ScenarioConfig]:
    """Define the full suite of management scenarios (A through G)."""
    return [
        ScenarioConfig(
            name="A. Current Operations",
            description="Baseline 4 cities, 00:00-04:00, 16 stores, actual 50/50 free-delivery split.",
            delivery_fee_mode="baseline_actual",
        ),
        ScenarioConfig(
            name="B. Shorter Hours (00:00-02:00)",
            description="Operate 00:00-02:00 only (captures 71.8% of night orders, 50% proportional store cost).",
            operating_hours=[0, 1],
            store_cost_hour_scaling="proportional",
        ),
        ScenarioConfig(
            name="C1. Bengaluru Only",
            description="Restrict night operations to Bengaluru (4 stores).",
            cities=["Bengaluru"],
        ),
        ScenarioConfig(
            name="C2. Mumbai Only",
            description="Restrict night operations to Mumbai (4 stores).",
            cities=["Mumbai"],
        ),
        ScenarioConfig(
            name="C3. Bengaluru + Mumbai",
            description="Operate night delivery in top-2 dense cities only (8 stores).",
            cities=["Bengaluru", "Mumbai"],
        ),
        ScenarioConfig(
            name="D1. Flat Delivery Fee INR 20",
            description="Charge INR 20 flat delivery fee to all night orders.",
            delivery_fee_mode="flat",
            flat_delivery_fee_inr=20.0,
        ),
        ScenarioConfig(
            name="D2. Flat Delivery Fee INR 25",
            description="End free delivery; revert all users to Control INR 25 fee.",
            delivery_fee_mode="flat",
            flat_delivery_fee_inr=25.0,
        ),
        ScenarioConfig(
            name="D3. Flat Delivery Fee INR 30",
            description="Charge INR 30 flat delivery fee with base elasticity assumption.",
            delivery_fee_mode="flat",
            flat_delivery_fee_inr=30.0,
        ),
        ScenarioConfig(
            name="D4. Flat Delivery Fee INR 35",
            description="Charge INR 35 flat delivery fee with base elasticity assumption.",
            delivery_fee_mode="flat",
            flat_delivery_fee_inr=35.0,
        ),
        ScenarioConfig(
            name="E1. MOV INR 500",
            description="Minimum Order Value INR 500 (base retention & AOV uplift assumption).",
            mov_threshold_inr=500.0,
        ),
        ScenarioConfig(
            name="E2. MOV INR 550",
            description="Minimum Order Value INR 550 (base retention & AOV uplift assumption).",
            mov_threshold_inr=550.0,
        ),
        ScenarioConfig(
            name="E3. MOV INR 600",
            description="Minimum Order Value INR 600 (base retention & AOV uplift assumption).",
            mov_threshold_inr=600.0,
        ),
        ScenarioConfig(
            name="F1. Targeted Free Delivery (Hybrid)",
            description="Free delivery for Hybrid users only; INR 25 fee for others.",
            delivery_fee_mode="targeted_free",
            flat_delivery_fee_inr=25.0,
            free_delivery_target_segment="Hybrid",
        ),
        ScenarioConfig(
            name="F2. Targeted Free Delivery (Night Repeat)",
            description="Free delivery for Night Repeat (2+) users; INR 25 fee for others.",
            delivery_fee_mode="targeted_free",
            flat_delivery_fee_inr=25.0,
            free_delivery_target_segment="Night Repeat",
        ),
        ScenarioConfig(
            name="G. Combined Optimal (BLR+MUM, 00-02h, Fee INR 30)",
            description="Bengaluru + Mumbai, 00:00-02:00, flat INR 30 delivery fee.",
            cities=["Bengaluru", "Mumbai"],
            operating_hours=[0, 1],
            delivery_fee_mode="flat",
            flat_delivery_fee_inr=30.0,
        ),
    ]


def run_phase6() -> dict:
    """Execute all NightOps scenarios, reconcile against Phase 4, and export all CSVs & report."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/5] Loading Phase 4 & Phase 5 datasets...")
    order_econ = pd.read_csv(PROCESSED_DIR / "order_economics.csv")
    cust_feat = pd.read_csv(PROCESSED_DIR / "customer_features.csv")
    city_econ = pd.read_csv(PROCESSED_DIR / "city_economics.csv")
    stores = pd.read_csv(RAW_FILES["stores"])
    costs = load_cost_params()
    gm = float(costs["gross_margin_on_goods"])

    base_night = prepare_base_night_orders(order_econ, cust_feat)

    print("[2/5] Running 15 NightOps management scenarios...")
    summaries, city_frames, hourly_frames, cap_frames, be_rows, assumption_rows = [], [], [], [], [], []
    for cfg in get_standard_scenarios():
        res = run_scenario(cfg, base_night, stores, gross_margin_rate=gm)
        summaries.append(res["summary"])
        city_frames.append(res["city_df"])
        hourly_frames.append(res["hourly_df"])
        cap_frames.append(res["capacity_df"])
        be_rows.append(res["break_even"])
        assumption_rows.extend(res["assumptions"])

    # Reconcile Scenario A against Phase 4 Night actuals
    p4_night = city_econ[city_econ["day_night"] == "Night"]
    p4_cm = round(float(p4_night["contribution_margin_inr"].sum()), 2)
    p4_orders = int(p4_night["orders"].sum())
    base_s = summaries[0]
    if abs(base_s["contribution_margin_inr"] - p4_cm) > 1.0 or int(base_s["orders"]) != p4_orders:
        raise AssertionError(f"Baseline reconciliation failed! Sim={base_s}, Phase4={(p4_orders, p4_cm)}")
    print(f"      Baseline reconciled with Phase 4: orders={p4_orders:,}, CM=INR {p4_cm:,.2f}")

    print("[3/5] Building comparison & sensitivity tables...")
    comp_df = build_comparison_table(summaries)
    sens_df = run_nightops_sensitivity(base_night, stores, gross_margin_rate=gm)

    print("[4/5] Exporting 8 Phase 6 CSV outputs...")
    pd.DataFrame(summaries).to_csv(PROCESSED_DIR / "scenario_results.csv", index=False)
    comp_df.to_csv(PROCESSED_DIR / "scenario_comparison.csv", index=False)
    pd.concat(city_frames, ignore_index=True).to_csv(PROCESSED_DIR / "scenario_city_results.csv", index=False)
    pd.concat(hourly_frames, ignore_index=True).to_csv(PROCESSED_DIR / "scenario_hourly_results.csv", index=False)
    sens_df.to_csv(PROCESSED_DIR / "scenario_sensitivity.csv", index=False)
    pd.DataFrame(assumption_rows).to_csv(PROCESSED_DIR / "scenario_assumptions.csv", index=False)
    pd.DataFrame(be_rows).to_csv(PROCESSED_DIR / "scenario_break_even.csv", index=False)
    pd.concat(cap_frames, ignore_index=True).to_csv(PROCESSED_DIR / "scenario_rider_capacity.csv", index=False)

    print("[5/5] Writing reports/phase6_nightops_simulator.md...")
    md = [
        "# Phase 6: NightOps Decision Simulator Report",
        "",
        "## 1. Simulator Architecture & Phase 4 Reconciliation",
        "- Reuses exact Phase 4 accounting: `Net Revenue = 22% * (GMV - Discount - Refund) + Delivery Fee`; `Contribution Margin = Net Revenue - Rider Cost - INR 7 Packaging - Operating Store-Night Cost`.",
        f"- **Baseline Reconciliation**: `A. Current Operations` reproduces Phase 4 Night actuals: **{p4_orders:,} orders**, **INR {p4_cm:,.2f}** Contribution Margin (`-24.36/order`).",
        "",
        "## 2. Demand-Response Methodology",
        "1. **Experimentally Estimated**: Free delivery vs Control (INR 25) uses the Phase 4 RCT lift (`+14.855%`) applied only to the arm whose fee changes (preventing double-counting).",
        "2. **Observed Empirical Structure**: Shorter hours (`00:00-02:00`) use the observed hourly share (`71.83%` of night orders); city/segment splits use observed shares.",
        "3. **Scenario Assumptions**: Fee elasticity above INR 25 and MOV order retention/AOV uplift are explicitly marked as `Scenario Assumption` with `conservative`, `base`, and `optimistic` cases.",
        "",
        "## 3. Scenario Comparison (56-Night Equivalent)",
        "",
        comp_df[["scenario", "orders", "net_revenue_inr", "variable_cost_inr", "fixed_cost_inr", "contribution_margin_inr", "cm_per_order_inr", "delta_cm_vs_baseline_inr", "is_profitable"]].to_string(index=False),
        "",
        "## 4. Sensitivity Analysis (Conservative / Base / Optimistic)",
        "",
        sens_df.to_string(index=False),
        "",
        "## 5. Key Limitations & Recommendations",
        "- **Limitations**: 56-day post-launch history; no causal data on MOV thresholds or fees above INR 25.",
        "- **Recommended Scenarios**: `G. Combined Optimal (BLR+MUM, 00-02h, Fee INR 30)` and `B. Shorter Hours (00:00-02:00)` / `E3. MOV INR 600` (if MOV retention holds >=58%).",
        "",
    ]
    (REPORTS_DIR / "phase6_nightops_simulator.md").write_text("\n".join(md), encoding="utf-8")
    print("Phase 6 completed successfully!")
    return {"comparison": comp_df, "sensitivity": sens_df}


if __name__ == "__main__":
    run_phase6()
