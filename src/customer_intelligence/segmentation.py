"""Customer segmentation into mutually exclusive segments and behavioral tiers."""

from typing import Tuple
import pandas as pd


def classify_customers(feat_df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Classify customers into:
    - Mutually exclusive `segment`: Hybrid, Night-Only, Day-Only
    - Separate behavioral attribute `night_frequency_tier`: Night Repeat (2+), Night Occasional (1), No Night Orders (0)
    """
    df = feat_df.copy()

    def _seg(row):
        if row["night_orders"] > 0 and row["day_orders"] > 0:
            return "Hybrid"
        if row["night_orders"] > 0:
            return "Night-Only"
        return "Day-Only"

    def _night_tier(n):
        if n >= 2:
            return "Night Repeat"
        if n == 1:
            return "Night Occasional"
        return "No Night Orders"

    df["segment"] = df.apply(_seg, axis=1)
    df["night_frequency_tier"] = df["night_orders"].apply(_night_tier)

    summary = (
        df.groupby("segment", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            avg_total_orders=("total_orders", "mean"),
            avg_night_orders=("night_orders", "mean"),
            avg_day_orders=("day_orders", "mean"),
            avg_aov=("aov", "mean"),
            avg_net_gmv_inr=("net_gmv", "mean"),
            total_net_gmv_inr=("net_gmv", "sum"),
            avg_variable_cm_inr=("variable_cm", "mean"),
            total_variable_cm_inr=("variable_cm", "sum"),
            avg_contribution_margin_inr=("contribution_margin", "mean"),
            total_contribution_margin_inr=("contribution_margin", "sum"),
        )
        .sort_values("customers", ascending=False)
        .reset_index(drop=True)
    )
    for col in summary.columns:
        if col not in ("segment", "customers"):
            summary[col] = summary[col].round(2)

    return df, summary
