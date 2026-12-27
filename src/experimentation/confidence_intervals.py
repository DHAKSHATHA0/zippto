"""Analytical and user-level bootstrap 95% confidence intervals."""

from typing import Dict
import numpy as np
import pandas as pd


def bootstrap_diff_and_lift_ci(
    t_vals: np.ndarray,
    c_vals: np.ndarray,
    n_boot: int = 2000,
    seed: int = 42,
) -> Dict:
    """
    Compute user-level bootstrap 95% percentile CIs for absolute difference and relative lift (%).
    """
    rng = np.random.default_rng(seed)
    n_t = len(t_vals)
    n_c = len(c_vals)

    diffs = np.empty(n_boot, dtype=float)
    lifts = np.empty(n_boot, dtype=float)

    for i in range(n_boot):
        t_sample = t_vals[rng.integers(0, n_t, size=n_t)]
        c_sample = c_vals[rng.integers(0, n_c, size=n_c)]
        m_t = np.mean(t_sample)
        m_c = np.mean(c_sample)
        diffs[i] = m_t - m_c
        lifts[i] = ((m_t - m_c) / m_c * 100.0) if m_c != 0 else 0.0

    return {
        "diff_ci_low": round(float(np.percentile(diffs, 2.5)), 6),
        "diff_ci_high": round(float(np.percentile(diffs, 97.5)), 6),
        "lift_ci_low_pct": round(float(np.percentile(lifts, 2.5)), 4),
        "lift_ci_high_pct": round(float(np.percentile(lifts, 97.5)), 4),
    }


def add_bootstrap_cis(stat_df: pd.DataFrame, users_df: pd.DataFrame, sl_night_df: pd.DataFrame) -> pd.DataFrame:
    """Attach bootstrap 95% CIs to the statistical results table."""
    t_u = users_df[users_df["experiment_group"] == "free_delivery"]
    c_u = users_df[users_df["experiment_group"] == "control"]

    col_map = {
        "Night Orders per Assigned User (Primary)": "night_orders",
        "Night User Penetration Rate (1+ Night Orders)": "ordered_night_any",
        "Night Repeat User Rate (2+ Night Orders / Assigned)": "ordered_night_repeat",
        "Night Variable CM per Assigned User (INR)": "night_var_cm",
        "Night Total CM per Assigned User (INR)": "night_total_cm",
        "Night Net Revenue per Assigned User (INR)": "night_net_rev",
        "Day Orders per Assigned User (Spillover Check)": "day_orders",
        "Total Orders per Assigned User": "total_orders",
    }

    user_aov = sl_night_df.groupby(["customer_id", "experiment_group"], as_index=False)["gmv"].mean()

    ci_rows = []
    for _, row in stat_df.iterrows():
        metric = row["metric"]
        if metric in col_map:
            col = col_map[metric]
            ci = bootstrap_diff_and_lift_ci(
                t_u[col].to_numpy(dtype=float),
                c_u[col].to_numpy(dtype=float),
            )
        else:
            ci = bootstrap_diff_and_lift_ci(
                user_aov[user_aov["experiment_group"] == "free_delivery"]["gmv"].to_numpy(dtype=float),
                user_aov[user_aov["experiment_group"] == "control"]["gmv"].to_numpy(dtype=float),
            )
        ci_rows.append(ci)

    ci_df = pd.DataFrame(ci_rows)
    return pd.concat([stat_df.reset_index(drop=True), ci_df], axis=1)
