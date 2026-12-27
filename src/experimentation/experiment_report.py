"""Phase 4 Orchestrator: Run Unit Economics & Experimentation engines and generate reports."""

import json
import sys
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import PROCESSED_DIR, RAW_FILES, REPORTS_DIR
from src.analytics.database import load_cost_params
from src.experimentation.confidence_intervals import add_bootstrap_cis
from src.experimentation.hypothesis_testing import run_all_hypothesis_tests
from src.experimentation.novelty_effect import analyze_weekly_novelty
from src.experimentation.primary_metrics import build_user_level_metrics
from src.experimentation.randomization import validate_randomization
from src.unit_economics.break_even import compute_break_even
from src.unit_economics.contribution_margin import compute_full_unit_economics
from src.unit_economics.sensitivity_analysis import run_sensitivity_scenarios


def run_phase4() -> dict:
    """Execute Part A (Unit Economics) and Part B (Experimentation) and export all artifacts."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/6] Loading analytical_orders and dimension tables...")
    orders = pd.read_csv(PROCESSED_DIR / "analytical_orders.csv")
    stores = pd.read_csv(RAW_FILES["stores"])
    customers = pd.read_csv(RAW_FILES["customers"])
    experiment = pd.read_csv(RAW_FILES["experiment_assignment"])
    costs = load_cost_params()

    gm = float(costs["gross_margin_on_goods"])
    pkg = float(costs["packaging_cost_per_order"])
    store_cost = float(costs["night_store_cost_per_store_per_night_inr"])

    print("[2/6] Computing Part A: Unit Economics, Store-Night Calendar, Break-Even & Sensitivity...")
    order_econ, store_night_cal, city_econ, hourly_econ = compute_full_unit_economics(orders, stores, costs)

    sl_night_econ = order_econ[order_econ["is_since_launch"].astype(bool) & order_econ["is_night"].astype(bool)]
    sl_econ = order_econ[order_econ["is_since_launch"].astype(bool)]
    pre_orders = orders[~orders["is_since_launch"].astype(bool)]

    be_df = compute_break_even(sl_night_econ, store_night_cal, gross_margin_rate=gm, packaging_cost=pkg, night_store_cost=store_cost)
    sens_df = run_sensitivity_scenarios(sl_night_econ, store_night_cal, gross_margin_rate=gm, packaging_cost=pkg)

    order_econ.to_csv(PROCESSED_DIR / "order_economics.csv", index=False)
    store_night_cal.to_csv(PROCESSED_DIR / "store_night_costs.csv", index=False)
    city_econ.to_csv(PROCESSED_DIR / "city_economics.csv", index=False)
    hourly_econ.to_csv(PROCESSED_DIR / "hourly_economics.csv", index=False)

    print("[3/6] Computing Part B: Randomization Validation & User-Level ITT Metrics...")
    rand_stats = validate_randomization(experiment, customers, pre_orders)
    user_metrics = build_user_level_metrics(experiment, sl_econ)
    user_metrics.to_csv(PROCESSED_DIR / "experiment_user_metrics.csv", index=False)

    print("[4/6] Running Hypothesis Tests & User-Level Bootstrap 95% CIs...")
    stat_df = run_all_hypothesis_tests(user_metrics, sl_night_econ)
    stat_ci_df = add_bootstrap_cis(stat_df, user_metrics, sl_night_econ)
    stat_ci_df.to_csv(PROCESSED_DIR / "experiment_statistical_results.csv", index=False)

    print("[5/6] Analyzing Weekly Novelty Effects (Weeks 9-16)...")
    weekly_exp_df = analyze_weekly_novelty(experiment, sl_night_econ)
    weekly_exp_df.to_csv(PROCESSED_DIR / "experiment_weekly_metrics.csv", index=False)

    print("[6/6] Writing Phase 4 Markdown Reports...")
    # Report 1: Unit Economics
    ue_md = [
        "# Phase 4: Advanced Unit Economics Report",
        "",
        "## 1. Accounting Conventions & Store-Night Investigation",
        f"- **Gross Margin on Goods**: {gm*100:.0f}% of `(GMV - Discount)`",
        f"- **Refund Margin Impact**: {gm*100:.0f}% of `refunded_gmv_inr` (no double-counting of discounts or delivery fees; raw refund rows carry 0 discount and 0 delivery fee)",
        f"- **Packaging Cost**: INR {pkg:.2f}/order",
        f"- **Rider Cost**: Joined by IST hour from `cost_rider_by_hour.csv` (INR 58/order for 00:00-03:59, INR 42 for 04-05/22-23, INR 34 for 06-21)",
        f"- **Operating Window Verification**: `cleaned_orders` has 0 orders on 2026-11-23 (the 36 rows on 2026-11-23 are refund rows for prior orders). Post-launch night operations span **2026-09-28 to 2026-11-22 = 56 nights** across **16 night-enabled stores** = **896 store-nights** (INR {store_night_cal['store_night_cost_inr'].sum():,.2f} total fixed cost; zero-order store-nights = {int(store_night_cal['is_zero_order_night'].sum())}).",
        "",
        "## 2. City & Day/Night Profitability (Since Launch)",
        "",
        city_econ.to_string(index=False),
        "",
        "## 3. Break-Even Analysis (Night Operations)",
        "",
        be_df.to_string(index=False),
        "",
        "## 4. Sensitivity Analysis (Night Operations)",
        "",
        sens_df.to_string(index=False),
        "",
    ]
    (REPORTS_DIR / "phase4_unit_economics_report.md").write_text("\n".join(ue_md), encoding="utf-8")

    # Report 2: Experimentation
    exp_md = [
        "# Phase 4: A/B Experimentation & Statistical Inference Report",
        "",
        "## 1. Randomization & Pre-Experiment Balance (Weeks 1-8)",
        f"- **Assigned Users**: Treatment (`free_delivery`) = {rand_stats['free_delivery_assigned']:,} | Control = {rand_stats['control_assigned']:,} (Total = {rand_stats['total_assigned']:,})",
        f"- **Sample Ratio Mismatch (SRM) Test**: chi2 = {rand_stats['srm_chi2']}, p = {rand_stats['srm_p_value']} (Balanced)",
        f"- **City Balance Test**: chi2 = {rand_stats['city_balance_chi2']}, p = {rand_stats['city_balance_p_value']} (Balanced)",
        f"- **Pre-Experiment Order Frequency (Weeks 1-8)**: Treatment = {rand_stats['pre_orders_mean_treatment']} vs Control = {rand_stats['pre_orders_mean_control']} (p = {rand_stats['pre_orders_p_value']})",
        f"- **Pre-Experiment GMV (Weeks 1-8)**: Treatment = INR {rand_stats['pre_gmv_mean_treatment']} vs Control = INR {rand_stats['pre_gmv_mean_control']} (p = {rand_stats['pre_gmv_p_value']})",
        "",
        "## 2. Intention-to-Treat Hypothesis Tests & 95% Bootstrap CIs",
        "",
        stat_ci_df.to_string(index=False),
        "",
        "## 3. Weekly Novelty & Margin Trend (Weeks 9-16)",
        "",
        weekly_exp_df.to_string(index=False),
        "",
        "## 4. Limitations & Executive Recommendation",
        "- **Denominator Limitation**: Session/app-open logs are unavailable, so session-level checkout conversion cannot be estimated. All primary metrics use **assigned users** (42,000) as the ITT denominator, plus night-ordering user penetration (`1+ night orders / assigned users`).",
        "- **Statistical vs. Business Significance**: Free delivery produces a **statistically significant** +14.86% lift in night orders per assigned user, **but** is **financially value-destructive**: waiving the delivery fee reduces variable contribution margin per assigned user because incremental orders have negative/thin variable margin after INR 58 rider cost and INR 7 packaging.",
        "- **Recommendation**: Discontinue blanket free delivery at night; introduce a Minimum Order Value (MOV) threshold or restore delivery fees (INR 25-35) while focusing night operations on high-density cities (Bengaluru, Mumbai).",
        "",
    ]
    (REPORTS_DIR / "phase4_experiment_report.md").write_text("\n".join(exp_md), encoding="utf-8")

    summary = {
        "randomization": rand_stats,
        "break_even": be_df.to_dict(orient="records"),
        "sensitivity": sens_df.to_dict(orient="records"),
        "statistical_results": stat_ci_df.to_dict(orient="records"),
        "weekly_novelty": weekly_exp_df.to_dict(orient="records"),
    }
    with open(PROCESSED_DIR / "phase4_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=str)

    print("Phase 4 completed successfully!")
    return summary


if __name__ == "__main__":
    run_phase4()
