"""Historical realized customer value metrics (8-week post-launch window)."""

import pandas as pd


def compute_customer_value(cust_df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute historical realized revenue & contribution margin per customer
    across segments and night repeat tiers (explicitly NOT true forward LTV).
    """
    by_seg = (
        cust_df.groupby("segment", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            avg_net_gmv_inr=("net_gmv", "mean"),
            avg_net_revenue_inr=("net_revenue_contribution", "mean"),
            avg_variable_cm_inr=("variable_cm", "mean"),
            avg_total_cm_inr=("contribution_margin", "mean"),
        )
        .assign(grouping="Primary Segment")
        .rename(columns={"segment": "group_name"})
    )

    by_tier = (
        cust_df.groupby("night_frequency_tier", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            avg_net_gmv_inr=("net_gmv", "mean"),
            avg_net_revenue_inr=("net_revenue_contribution", "mean"),
            avg_variable_cm_inr=("variable_cm", "mean"),
            avg_total_cm_inr=("contribution_margin", "mean"),
        )
        .assign(grouping="Night Frequency Tier")
        .rename(columns={"night_frequency_tier": "group_name"})
    )

    combined = pd.concat([by_seg, by_tier], ignore_index=True)
    for col in ["avg_net_gmv_inr", "avg_net_revenue_inr", "avg_variable_cm_inr", "avg_total_cm_inr"]:
        combined[col] = combined[col].round(2)
    return combined[["grouping", "group_name", "customers", "avg_net_gmv_inr", "avg_net_revenue_inr", "avg_variable_cm_inr", "avg_total_cm_inr"]]
