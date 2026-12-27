"""Build chronological daily, city-daily, and hourly datasets for forecasting."""

from typing import Dict
import pandas as pd


def build_forecasting_datasets(order_econ_df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """
    Build daily demand datasets from order_economics.
    Post-launch night series spans 56 days (2026-09-28 to 2026-11-22).
    """
    sl = order_econ_df[order_econ_df["is_since_launch"].astype(bool)].copy()
    sl["date"] = pd.to_datetime(sl["order_date"])

    night = sl[sl["is_night"].astype(bool)]
    day = sl[~sl["is_night"].astype(bool)]

    daily_night = (
        night.groupby("date", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_net_gmv=("net_gmv", "sum"),
            night_discount=("discount", "sum"),
            night_refunds=("refunded_gmv_inr", "sum"),
            night_delivery_fee=("delivery_fee_contribution", "sum"),
            night_rider_cost=("rider_cost", "sum"),
            night_var_cm=("variable_contribution_margin", "sum"),
            night_total_cm=("contribution_margin", "sum"),
        )
        .sort_values("date")
        .reset_index(drop=True)
    )
    daily_day = (
        day.groupby("date", as_index=False)
        .agg(day_orders=("order_id", "count"), day_gmv=("gmv", "sum"))
    )
    daily = daily_night.merge(daily_day, on="date", how="left")
    daily["night_aov"] = (daily["night_gmv"] / daily["night_orders"]).round(2)

    city_daily = (
        night.groupby(["city", "date"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_var_cm=("variable_contribution_margin", "sum"),
            night_total_cm=("contribution_margin", "sum"),
        )
        .sort_values(["city", "date"])
        .reset_index(drop=True)
    )

    hourly_shares = (
        night.groupby("order_hour", as_index=False)
        .agg(orders=("order_id", "count"))
    )
    hourly_shares["share"] = hourly_shares["orders"] / hourly_shares["orders"].sum()

    return {
        "daily": daily,
        "city_daily": city_daily,
        "hourly_shares": hourly_shares,
    }
