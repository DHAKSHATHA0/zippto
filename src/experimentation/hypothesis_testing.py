"""User-level hypothesis testing (Welch t-test, Mann-Whitney U, and Z-test)."""

from typing import Dict, List
import numpy as np
import pandas as pd
from scipy import stats


def evaluate_metric_ttest(t_vals: np.ndarray, c_vals: np.ndarray) -> Dict:
    """Compute Welch's t-test, Mann-Whitney U p-value, absolute diff, and relative lift."""
    t_mean = float(np.mean(t_vals))
    c_mean = float(np.mean(c_vals))
    diff = t_mean - c_mean
    rel_lift_pct = (diff / c_mean * 100.0) if c_mean != 0 else 0.0

    se = float(np.sqrt(np.var(t_vals, ddof=1) / len(t_vals) + np.var(c_vals, ddof=1) / len(c_vals)))
    t_stat, p_val = stats.ttest_ind(t_vals, c_vals, equal_var=False)
    _, mw_p = stats.mannwhitneyu(t_vals, c_vals, alternative="two-sided")

    return {
        "treatment_mean": round(t_mean, 6),
        "control_mean": round(c_mean, 6),
        "abs_diff": round(diff, 6),
        "rel_lift_pct": round(rel_lift_pct, 4),
        "std_error": round(se, 6),
        "t_stat": round(float(t_stat), 4),
        "p_value": float(p_val),
        "mann_whitney_p_value": float(mw_p),
        "statistically_significant_95": bool(p_val < 0.05),
    }


def run_all_hypothesis_tests(users_df: pd.DataFrame, sl_night_df: pd.DataFrame) -> pd.DataFrame:
    """Run user-level hypothesis tests across primary and secondary experiment metrics."""
    t_u = users_df[users_df["experiment_group"] == "free_delivery"]
    c_u = users_df[users_df["experiment_group"] == "control"]

    metrics_spec = [
        ("Night Orders per Assigned User (Primary)", "night_orders", t_u, c_u),
        ("Night User Penetration Rate (1+ Night Orders)", "ordered_night_any", t_u, c_u),
        ("Night Repeat User Rate (2+ Night Orders / Assigned)", "ordered_night_repeat", t_u, c_u),
        ("Night Variable CM per Assigned User (INR)", "night_var_cm", t_u, c_u),
        ("Night Total CM per Assigned User (INR)", "night_total_cm", t_u, c_u),
        ("Night Net Revenue per Assigned User (INR)", "night_net_rev", t_u, c_u),
        ("Day Orders per Assigned User (Spillover Check)", "day_orders", t_u, c_u),
        ("Total Orders per Assigned User", "total_orders", t_u, c_u),
    ]

    results: List[Dict] = []
    for label, col, df_t, df_c in metrics_spec:
        res = evaluate_metric_ttest(df_t[col].to_numpy(dtype=float), df_c[col].to_numpy(dtype=float))
        res["metric"] = label
        res["unit"] = "Assigned User (ITT)"
        results.append(res)

    # User-level mean night AOV among night-ordering users (conditional on ordering)
    user_aov = sl_night_df.groupby(["customer_id", "experiment_group"], as_index=False)["gmv"].mean()
    t_aov = user_aov[user_aov["experiment_group"] == "free_delivery"]["gmv"].to_numpy(dtype=float)
    c_aov = user_aov[user_aov["experiment_group"] == "control"]["gmv"].to_numpy(dtype=float)
    aov_res = evaluate_metric_ttest(t_aov, c_aov)
    aov_res["metric"] = "Night AOV per Night-Ordering User (INR)"
    aov_res["unit"] = "Night-Ordering User"
    results.append(aov_res)

    cols = [
        "metric", "unit", "treatment_mean", "control_mean", "abs_diff",
        "rel_lift_pct", "std_error", "t_stat", "p_value", "mann_whitney_p_value",
        "statistically_significant_95",
    ]
    return pd.DataFrame(results)[cols]
