"""Randomization balance, SRM check, and pre-experiment A/A validation."""

from typing import Dict
import numpy as np
import pandas as pd
from scipy import stats


def validate_randomization(
    experiment_df: pd.DataFrame,
    customers_df: pd.DataFrame,
    pre_launch_orders_df: pd.DataFrame,
) -> Dict:
    """
    Validate experiment assignment integrity, Sample Ratio Mismatch (SRM),
    city balance, and pre-experiment (Weeks 1-8) behavioral balance.
    """
    assert experiment_df["customer_id"].is_unique, "Duplicate customer_id in experiment_assignment"
    assert set(experiment_df["experiment_group"].unique()) == {"free_delivery", "control"}

    counts = experiment_df["experiment_group"].value_counts()
    n_t = int(counts["free_delivery"])
    n_c = int(counts["control"])
    n_total = n_t + n_c

    # SRM chi-square test against 50/50 split
    srm_chi2, srm_p = stats.chisquare([n_t, n_c], f_exp=[n_total / 2.0, n_total / 2.0])

    # City balance
    merged_cust = experiment_df.merge(customers_df, on="customer_id", how="left")
    city_ct = pd.crosstab(merged_cust["city"], merged_cust["experiment_group"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

    # Pre-experiment orders per assigned user (Weeks 1-8)
    pre_agg = (
        pre_launch_orders_df.groupby("customer_id", as_index=False)
        .agg(pre_orders=("order_id", "count"), pre_gmv=("gmv", "sum"))
    )
    user_pre = experiment_df[["customer_id", "experiment_group"]].merge(pre_agg, on="customer_id", how="left")
    user_pre["pre_orders"] = user_pre["pre_orders"].fillna(0.0)
    user_pre["pre_gmv"] = user_pre["pre_gmv"].fillna(0.0)

    t_pre = user_pre[user_pre["experiment_group"] == "free_delivery"]
    c_pre = user_pre[user_pre["experiment_group"] == "control"]

    _, pre_ord_p = stats.ttest_ind(t_pre["pre_orders"], c_pre["pre_orders"], equal_var=False)
    _, pre_gmv_p = stats.ttest_ind(t_pre["pre_gmv"], c_pre["pre_gmv"], equal_var=False)

    return {
        "total_assigned": n_total,
        "free_delivery_assigned": n_t,
        "control_assigned": n_c,
        "treatment_share_pct": round(100.0 * n_t / n_total, 4),
        "srm_chi2": round(float(srm_chi2), 4),
        "srm_p_value": round(float(srm_p), 4),
        "city_balance_chi2": round(float(city_chi2), 4),
        "city_balance_p_value": round(float(city_p), 4),
        "pre_orders_mean_treatment": round(float(t_pre["pre_orders"].mean()), 4),
        "pre_orders_mean_control": round(float(c_pre["pre_orders"].mean()), 4),
        "pre_orders_p_value": round(float(pre_ord_p), 4),
        "pre_gmv_mean_treatment": round(float(t_pre["pre_gmv"].mean()), 2),
        "pre_gmv_mean_control": round(float(c_pre["pre_gmv"].mean()), 2),
        "pre_gmv_p_value": round(float(pre_gmv_p), 4),
    }
