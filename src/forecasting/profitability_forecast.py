"""Phase 5 Orchestrator: Customer Intelligence, 4-Week Forecasting & Profitability Forecast."""

import sys
from pathlib import Path
from typing import Dict

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import PROCESSED_DIR, RAW_FILES, REPORTS_DIR
from src.analytics.database import load_cost_params
from src.customer_intelligence.cohort_analysis import build_weekly_cohorts
from src.customer_intelligence.customer_value import compute_customer_value
from src.customer_intelligence.feature_engineering import build_customer_features
from src.customer_intelligence.retention import summarize_retention
from src.customer_intelligence.segmentation import classify_customers
from src.customer_intelligence.spillover_analysis import analyze_daytime_spillover
from src.forecasting.dataset_builder import build_forecasting_datasets
from src.forecasting.demand_forecast import generate_four_week_forecasts
from src.forecasting.model_evaluation import evaluate_models_chronological


def forecast_profitability(
    daily_fc: pd.DataFrame,
    sl_night_econ: pd.DataFrame,
    stores_df: pd.DataFrame,
    cost_params: Dict,
) -> pd.DataFrame:
    """
    Connect 4-week demand forecast with Phase 4 unit economics across Baseline
    and alternative operating scenarios.
    """
    n_night_stores = int(stores_df["night_enabled"].sum())
    store_cost_per_night = float(cost_params["night_store_cost_per_store_per_night_inr"])
    pkg = float(cost_params["packaging_cost_per_order"])
    gm = float(cost_params["gross_margin_on_goods"])

    avg_net_rev_per_order = float(sl_night_econ["net_revenue_contribution"].mean())
    avg_fee_per_order = float(sl_night_econ["delivery_fee_contribution"].mean())
    avg_rider_per_order = float(sl_night_econ["rider_cost"].mean())
    avg_gmv = float(sl_night_econ["gmv"].mean())

    total_fc_orders = float(daily_fc["predicted_night_orders"].sum())
    horizon_days = len(daily_fc)

    scenarios = [
        ("Baseline Forecast (Current Ops)", 1.0, avg_fee_per_order, avg_gmv, avg_rider_per_order, n_night_stores),
        ("Scenario: Flat INR 30 Delivery Fee", 1.0, 30.0, avg_gmv, avg_rider_per_order, n_night_stores),
        ("Scenario: MOV INR 600 Target AOV", 1.0, avg_fee_per_order, 600.0, avg_rider_per_order, n_night_stores),
        ("Scenario: Bengaluru + Mumbai Only (8 Stores)", 19043 / 29343, avg_fee_per_order, avg_gmv, avg_rider_per_order, 8),
    ]

    rows = []
    for name, vol_mult, fee, target_gmv, rider, active_stores in scenarios:
        orders = total_fc_orders * vol_mult
        extra_aov_margin = gm * max(0.0, target_gmv - avg_gmv)
        net_rev_per_order = avg_net_rev_per_order - avg_fee_per_order + fee + extra_aov_margin
        rev_total = orders * net_rev_per_order
        rider_total = orders * rider
        pkg_total = orders * pkg
        store_total = active_stores * horizon_days * store_cost_per_night
        cm_total = rev_total - rider_total - pkg_total - store_total
        var_cm_per_order = net_rev_per_order - rider - pkg
        be_orders_per_sn = store_cost_per_night / var_cm_per_order if var_cm_per_order > 0 else float("inf")

        rows.append({
            "scenario": name,
            "forecast_horizon_days": horizon_days,
            "active_night_stores": active_stores,
            "predicted_night_orders": round(orders, 1),
            "expected_net_revenue_inr": round(rev_total, 2),
            "expected_rider_cost_inr": round(rider_total, 2),
            "expected_packaging_cost_inr": round(pkg_total, 2),
            "expected_store_cost_inr": round(store_total, 2),
            "expected_contribution_margin_inr": round(cm_total, 2),
            "expected_cm_per_order_inr": round(cm_total / orders, 2) if orders > 0 else 0.0,
            "breakeven_orders_per_store_night": round(be_orders_per_sn, 2),
        })

    return pd.DataFrame(rows)


def build_combined_intelligence(sl_econ: pd.DataFrame, cust_df: pd.DataFrame, city_econ: pd.DataFrame) -> pd.DataFrame:
    """
    Part C: Combine city-level repeat rate, demand, spillover, variable CM, and overall CM
    to identify where high demand/repeat coexists with negative overall CM.
    """
    sl_night = sl_econ[sl_econ["is_night"].astype(bool)]
    city_night_cust = (
        sl_night.groupby(["city", "customer_id"], as_index=False)["order_id"]
        .count()
        .assign(is_rep=lambda x: x["order_id"] >= 2)
        .groupby("city", as_index=False)
        .agg(night_customers=("customer_id", "count"), repeat_night_customers=("is_rep", "sum"))
    )
    city_night_cust["night_repeat_rate_pct"] = (
        100.0 * city_night_cust["repeat_night_customers"] / city_night_cust["night_customers"]
    ).round(2)

    hybrid_share = (
        cust_df[cust_df["night_orders"] > 0]
        .assign(is_hybrid=lambda x: x["segment"] == "Hybrid")
        .groupby("city", as_index=False)["is_hybrid"]
        .mean()
        .rename(columns={"is_hybrid": "hybrid_share_among_night_users"})
    )
    hybrid_share["hybrid_share_among_night_users"] = (hybrid_share["hybrid_share_among_night_users"] * 100.0).round(2)

    night_city = city_econ[city_econ["day_night"] == "Night"][
        ["city", "orders", "variable_cm_per_order_inr", "contribution_margin_per_order_inr", "contribution_margin_inr"]
    ]

    combined = night_city.merge(city_night_cust, on="city").merge(hybrid_share, on="city")
    combined["strategic_diagnosis"] = combined["contribution_margin_per_order_inr"].apply(
        lambda x: "High repeat & positive var CM, near break-even (optimize fee/MOV)"
        if x > -15
        else "High repeat & positive var CM, severe fixed-cost drag (pause or consolidate)"
    )
    return combined.sort_values("contribution_margin_per_order_inr", ascending=False).reset_index(drop=True)


def run_phase5() -> dict:
    """Execute Part A (Customer Intelligence), Part B (Forecasting), and Part C."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/6] Loading Phase 4 economics & dimension datasets...")
    order_econ = pd.read_csv(PROCESSED_DIR / "order_economics.csv")
    city_econ = pd.read_csv(PROCESSED_DIR / "city_economics.csv")
    exp_users = pd.read_csv(PROCESSED_DIR / "experiment_user_metrics.csv")
    customers = pd.read_csv(RAW_FILES["customers"])
    stores = pd.read_csv(RAW_FILES["stores"])
    experiment = pd.read_csv(RAW_FILES["experiment_assignment"])
    costs = load_cost_params()

    sl_econ = order_econ[order_econ["is_since_launch"].astype(bool)].copy()
    sl_night_econ = sl_econ[sl_econ["is_night"].astype(bool)].copy()

    print("[2/6] Part A: Building customer features, segments, cohorts, retention & spillover...")
    feat_df = build_customer_features(order_econ, customers, experiment)
    cust_df, seg_summary = classify_customers(feat_df)
    cohorts_df = build_weekly_cohorts(sl_econ, cust_df)
    retention_df = summarize_retention(cohorts_df)
    spillover_df = analyze_daytime_spillover(cust_df, exp_users)
    value_df = compute_customer_value(cust_df)

    cust_df.to_csv(PROCESSED_DIR / "customer_features.csv", index=False)
    seg_summary.to_csv(PROCESSED_DIR / "customer_segments.csv", index=False)
    cohorts_df.to_csv(PROCESSED_DIR / "customer_cohorts.csv", index=False)
    retention_df.to_csv(PROCESSED_DIR / "customer_retention.csv", index=False)
    spillover_df.to_csv(PROCESSED_DIR / "spillover_analysis.csv", index=False)

    print("[3/6] Part B: Building forecasting datasets & running chronological CV...")
    fc_data = build_forecasting_datasets(order_econ)
    eval_df, best_model, resid_std = evaluate_models_chronological(fc_data["daily"], test_days=14)
    eval_df.to_csv(PROCESSED_DIR / "forecast_evaluation.csv", index=False)
    print(f"      Selected best model (by out-of-sample RMSE): {best_model} (resid_std={resid_std:.2f})")

    print("[4/6] Generating 4-week demand & profitability forecasts...")
    daily_fc, city_fc, hourly_fc = generate_four_week_forecasts(
        fc_data["daily"], fc_data["city_daily"], fc_data["hourly_shares"],
        best_model_name=best_model, residual_std=resid_std, horizon_days=28,
    )
    prof_fc = forecast_profitability(daily_fc, sl_night_econ, stores, costs)

    daily_fc.to_csv(PROCESSED_DIR / "daily_forecast.csv", index=False)
    city_fc.to_csv(PROCESSED_DIR / "city_forecast.csv", index=False)
    hourly_fc.to_csv(PROCESSED_DIR / "hourly_forecast.csv", index=False)
    prof_fc.to_csv(PROCESSED_DIR / "profitability_forecast.csv", index=False)

    print("[5/6] Part C: Running combined customer-demand intelligence...")
    combined_df = build_combined_intelligence(sl_econ, cust_df, city_econ)

    print("[6/6] Writing Phase 5 Markdown reports...")
    ci_md = [
        "# Phase 5: Customer Intelligence Report",
        "",
        "## 1. Mutually Exclusive Customer Segments (Post-Launch Active Customers)",
        "",
        seg_summary.to_string(index=False),
        "",
        "## 2. Historical Realized Customer Value (8-Week Window — Not Forward LTV)",
        "",
        value_df.to_string(index=False),
        "",
        "## 3. Cohort Retention Summary (Weighted Retention % by Week Offset)",
        "",
        retention_df.to_string(index=False),
        "",
        "## 4. Daytime Spillover: Descriptive Correlation vs. Causal Experiment",
        "",
        spillover_df[["comparison", "evidence_type", "group_a_n", "group_a_day_orders_per_user", "group_b_n", "group_b_day_orders_per_user", "p_value_day_orders", "interpretation"]].to_string(index=False),
        "",
        "## 5. Combined Customer-Demand Intelligence (Part C)",
        "",
        combined_df.to_string(index=False),
        "",
    ]
    (REPORTS_DIR / "phase5_customer_intelligence.md").write_text("\n".join(ci_md), encoding="utf-8")

    city_fc_summary = city_fc.groupby("city", as_index=False).agg(
        predicted_4w_orders=("predicted_night_orders", "sum"),
        expected_4w_gmv_inr=("expected_gmv_inr", "sum"),
        peak_riders_needed_night=("est_riders_needed_night", "max"),
    )
    fc_md = [
        "# Phase 5: Four-Week Demand & Profitability Forecasting Report",
        "",
        "## 1. Chronological Model Evaluation (Train: 42 days | Test: Last 14 days)",
        "",
        eval_df.to_string(index=False),
        "",
        f"**Selected Model**: `{best_model}` (lowest out-of-sample RMSE).",
        "",
        "## 2. Four-Week City Demand Forecast (2026-11-23 to 2026-12-20)",
        "",
        city_fc_summary.to_string(index=False),
        "",
        "## 3. Four-Week Profitability Forecast (Model Forecasts — Not Actuals)",
        "",
        prof_fc.to_string(index=False),
        "",
        "## 4. Model Limitations",
        "- Post-launch night operations have only **56 days** (8 weeks) of history, which limits long-horizon seasonality estimation.",
        "- Free-delivery novelty decay observed in Weeks 9–16 means recent trailing demand (Weeks 15–16) is lower than launch-week peaks.",
        "",
    ]
    (REPORTS_DIR / "phase5_forecasting_report.md").write_text("\n".join(fc_md), encoding="utf-8")
    print("Phase 5 completed successfully!")
    return {
        "best_model": best_model,
        "eval_df": eval_df,
        "seg_summary": seg_summary,
        "prof_fc": prof_fc,
    }


if __name__ == "__main__":
    run_phase5()
