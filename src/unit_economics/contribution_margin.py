"""Contribution margin aggregation across cities, hours, stores, and weeks."""

from typing import Dict, Tuple
import pandas as pd

from src.unit_economics.cost_allocation import allocate_order_costs, build_store_night_calendar
from src.unit_economics.revenue import compute_order_revenue


def compute_full_unit_economics(
    orders_df: pd.DataFrame,
    stores_df: pd.DataFrame,
    cost_params: Dict,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Compute order-level economics and aggregate city & hourly economics (since launch).
    Returns (order_economics, store_night_costs, city_economics, hourly_economics).
    """
    gm = float(cost_params["gross_margin_on_goods"])
    pkg = float(cost_params["packaging_cost_per_order"])
    store_cost = float(cost_params["night_store_cost_per_store_per_night_inr"])

    rev_df = compute_order_revenue(orders_df, gross_margin_rate=gm)

    sl_night = rev_df[rev_df["is_since_launch"].astype(bool) & rev_df["is_night"].astype(bool)]
    store_night_cal = build_store_night_calendar(
        stores_df=stores_df,
        night_orders_df=sl_night,
        start_date="2026-09-28",
        end_date="2026-11-22",
        night_store_cost=store_cost,
    )

    econ = allocate_order_costs(rev_df, store_night_cal, packaging_cost=pkg)
    econ["variable_contribution_margin"] = (
        econ["net_revenue_contribution"] - econ["rider_cost"] - econ["packaging_cost"]
    ).round(4)
    econ["contribution_margin"] = (
        econ["variable_contribution_margin"] - econ["allocated_night_store_cost"]
    ).round(4)

    # Since-launch aggregations
    sl = econ[econ["is_since_launch"].astype(bool)].copy()

    city_store_costs = (
        store_night_cal.groupby("city", as_index=False)["store_night_cost_inr"]
        .sum()
        .rename(columns={"store_night_cost_inr": "calendar_store_cost_inr"})
    )

    city_econ = (
        sl.groupby(["city", "day_night"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            gross_gmv_inr=("gmv", "sum"),
            discount_inr=("discount", "sum"),
            refunded_gmv_inr=("refunded_gmv_inr", "sum"),
            net_gmv_inr=("net_gmv", "sum"),
            goods_gross_profit_inr=("goods_gross_profit", "sum"),
            delivery_fee_inr=("delivery_fee_contribution", "sum"),
            refund_margin_impact_inr=("refund_margin_impact", "sum"),
            net_revenue_contribution_inr=("net_revenue_contribution", "sum"),
            rider_cost_inr=("rider_cost", "sum"),
            packaging_cost_inr=("packaging_cost", "sum"),
            variable_cm_inr=("variable_contribution_margin", "sum"),
        )
        .merge(city_store_costs, on="city", how="left")
    )
    city_econ["store_cost_inr"] = city_econ.apply(
        lambda r: float(r["calendar_store_cost_inr"]) if r["day_night"] == "Night" else 0.0, axis=1
    )
    city_econ = city_econ.drop(columns=["calendar_store_cost_inr"])
    city_econ["contribution_margin_inr"] = (city_econ["variable_cm_inr"] - city_econ["store_cost_inr"]).round(2)
    city_econ["contribution_margin_per_order_inr"] = (
        city_econ["contribution_margin_inr"] / city_econ["orders"]
    ).round(2)
    city_econ["variable_cm_per_order_inr"] = (
        city_econ["variable_cm_inr"] / city_econ["orders"]
    ).round(2)

    total_night_store_cost = float(store_night_cal["store_night_cost_inr"].sum())
    hourly_econ = (
        sl.groupby(["order_hour", "day_night"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            net_gmv_inr=("net_gmv", "sum"),
            aov_inr=("gmv", "mean"),
            net_revenue_contribution_inr=("net_revenue_contribution", "sum"),
            rider_cost_inr=("rider_cost", "sum"),
            packaging_cost_inr=("packaging_cost", "sum"),
            variable_cm_inr=("variable_contribution_margin", "sum"),
        )
    )
    hourly_econ["store_cost_inr"] = hourly_econ["order_hour"].apply(
        lambda h: round(total_night_store_cost / 4.0, 2) if h < 4 else 0.0
    )
    hourly_econ["contribution_margin_inr"] = (hourly_econ["variable_cm_inr"] - hourly_econ["store_cost_inr"]).round(2)
    hourly_econ["contribution_margin_per_order_inr"] = (
        hourly_econ["contribution_margin_inr"] / hourly_econ["orders"]
    ).round(2)

    for col in ["gross_gmv_inr", "discount_inr", "refunded_gmv_inr", "net_gmv_inr",
                "goods_gross_profit_inr", "delivery_fee_inr", "refund_margin_impact_inr",
                "net_revenue_contribution_inr", "rider_cost_inr", "packaging_cost_inr", "variable_cm_inr"]:
        city_econ[col] = city_econ[col].round(2)

    for col in ["net_gmv_inr", "aov_inr", "net_revenue_contribution_inr",
                "rider_cost_inr", "packaging_cost_inr", "variable_cm_inr"]:
        hourly_econ[col] = hourly_econ[col].round(2)

    return econ, store_night_cal, city_econ, hourly_econ
