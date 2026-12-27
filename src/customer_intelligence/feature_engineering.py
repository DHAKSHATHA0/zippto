"""Customer-level feature engineering from cleaned delivered orders."""

import pandas as pd


def build_customer_features(order_econ_df: pd.DataFrame, customers_df: pd.DataFrame, experiment_df: pd.DataFrame) -> pd.DataFrame:
    """
    Build customer-level behavioral and financial features for post-launch active customers
    (matching Phase 3 v_customer_segments), plus pre-launch order history.
    """
    pre = order_econ_df[~order_econ_df["is_since_launch"].astype(bool)]
    sl = order_econ_df[order_econ_df["is_since_launch"].astype(bool)].copy()

    pre_agg = pre.groupby("customer_id", as_index=False).agg(
        pre_launch_orders=("order_id", "count"),
        pre_launch_gmv=("gmv", "sum"),
    )

    sl["night_gmv_val"] = sl["gmv"].where(sl["is_night"].astype(bool), 0.0)
    sl["day_gmv_val"] = sl["gmv"].where(~sl["is_night"].astype(bool), 0.0)

    agg = sl.groupby("customer_id", as_index=False).agg(
        total_orders=("order_id", "count"),
        night_orders=("is_night", "sum"),
        total_gmv=("gmv", "sum"),
        net_gmv=("net_gmv", "sum"),
        night_spending=("night_gmv_val", "sum"),
        day_spending=("day_gmv_val", "sum"),
        first_order_date=("order_date", "min"),
        last_order_date=("order_date", "max"),
        active_weeks=("week_number", "nunique"),
        net_revenue_contribution=("net_revenue_contribution", "sum"),
        variable_cm=("variable_contribution_margin", "sum"),
        contribution_margin=("contribution_margin", "sum"),
    )
    agg["night_orders"] = agg["night_orders"].astype(int)
    agg["day_orders"] = (agg["total_orders"] - agg["night_orders"]).astype(int)
    agg["aov"] = (agg["total_gmv"] / agg["total_orders"]).round(2)
    agg["avg_orders_per_active_week"] = (agg["total_orders"] / agg["active_weeks"]).round(3)
    agg["is_repeat_customer"] = agg["total_orders"] >= 2
    agg["is_night_repeat"] = agg["night_orders"] >= 2

    feat = (
        agg.merge(customers_df[["customer_id", "city", "signup_date"]], on="customer_id", how="left")
        .merge(experiment_df[["customer_id", "experiment_group"]], on="customer_id", how="left")
        .merge(pre_agg, on="customer_id", how="left")
    )
    feat["pre_launch_orders"] = feat["pre_launch_orders"].fillna(0).astype(int)
    feat["pre_launch_gmv"] = feat["pre_launch_gmv"].fillna(0.0).round(2)

    for col in ["total_gmv", "net_gmv", "night_spending", "day_spending", "net_revenue_contribution", "variable_cm", "contribution_margin"]:
        feat[col] = feat[col].round(2)

    return feat
