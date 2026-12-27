"""User-level intention-to-treat (ITT) metric aggregation."""

import pandas as pd


def build_user_level_metrics(
    experiment_df: pd.DataFrame,
    sl_econ_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Aggregate post-launch orders to the assigned-user level (42,000 users).
    Non-ordering users are explicitly retained with 0s for ITT analysis.
    """
    night_df = sl_econ_df[sl_econ_df["is_night"].astype(bool)]
    day_df = sl_econ_df[~sl_econ_df["is_night"].astype(bool)]

    night_agg = night_df.groupby("customer_id", as_index=False).agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
        night_net_gmv=("net_gmv", "sum"),
        night_delivery_fee=("delivery_fee_contribution", "sum"),
        night_net_rev=("net_revenue_contribution", "sum"),
        night_var_cm=("variable_contribution_margin", "sum"),
        night_total_cm=("contribution_margin", "sum"),
    )

    day_agg = day_df.groupby("customer_id", as_index=False).agg(
        day_orders=("order_id", "count"),
        day_gmv=("gmv", "sum"),
        day_var_cm=("variable_contribution_margin", "sum"),
    )

    users = (
        experiment_df[["customer_id", "experiment_group", "assigned_at"]]
        .merge(night_agg, on="customer_id", how="left")
        .merge(day_agg, on="customer_id", how="left")
    )

    zero_cols = [
        "night_orders", "night_gmv", "night_net_gmv", "night_delivery_fee",
        "night_net_rev", "night_var_cm", "night_total_cm",
        "day_orders", "day_gmv", "day_var_cm",
    ]
    for col in zero_cols:
        users[col] = users[col].fillna(0.0)

    users["night_orders"] = users["night_orders"].astype(int)
    users["day_orders"] = users["day_orders"].astype(int)
    users["total_orders"] = users["night_orders"] + users["day_orders"]
    users["ordered_night_any"] = (users["night_orders"] > 0).astype(int)
    users["ordered_night_repeat"] = (users["night_orders"] >= 2).astype(int)
    users["total_var_cm"] = users["night_var_cm"] + users["day_var_cm"]
    return users
