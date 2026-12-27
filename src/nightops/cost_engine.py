"""Phase 4-consistent financial calculation and rider capacity engine."""

from typing import Dict, Tuple
import numpy as np
import pandas as pd

from src.nightops.scenario_config import ScenarioConfig


def compute_scenario_financials(
    sim_orders: pd.DataFrame,
    store_cal: pd.DataFrame,
    op_meta: Dict,
    config: ScenarioConfig,
    gross_margin_rate: float = 0.22,
) -> Tuple[Dict, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Calculate exact Phase 4 unit economics and rider capacity on simulated orders.
    Returns (summary_dict, city_df, hourly_df, rider_capacity_df).
    """
    df = sim_orders.copy()
    w = df["order_weight"]

    rider_unit_cost = (
        float(config.rider_cost_per_order_inr)
        if config.rider_cost_per_order_inr is not None
        else df["rider_cost"].astype(float)
    )
    pkg_unit_cost = float(config.packaging_cost_per_order_inr)

    df["w_gmv"] = w * df["sim_gmv"]
    df["w_discount"] = w * df["sim_discount"]
    df["w_refund"] = w * df["sim_refund"]
    df["w_fee"] = w * df["sim_fee"]
    df["w_goods_gp"] = w * (gross_margin_rate * (df["sim_gmv"] - df["sim_discount"]))
    df["w_refund_impact"] = w * (gross_margin_rate * df["sim_refund"])
    df["w_net_rev"] = df["w_goods_gp"] - df["w_refund_impact"] + df["w_fee"]
    df["w_rider_cost"] = w * rider_unit_cost
    df["w_pkg_cost"] = w * pkg_unit_cost
    df["w_var_cm"] = df["w_net_rev"] - df["w_rider_cost"] - df["w_pkg_cost"]

    total_orders = float(w.sum())
    fixed_store_cost = float(op_meta["total_fixed_store_cost_inr"])
    total_net_rev = float(df["w_net_rev"].sum())
    total_var_cost = float(df["w_rider_cost"].sum() + df["w_pkg_cost"].sum())
    total_var_cm = float(df["w_var_cm"].sum())
    total_cm = total_var_cm - fixed_store_cost

    # City breakdown
    city_fixed = store_cal.groupby("city", as_index=False)["total_store_cost_inr"].sum().rename(
        columns={"total_store_cost_inr": "fixed_store_cost_inr"}
    )
    city_agg = df.groupby("city", as_index=False).agg(
        orders=("order_weight", "sum"),
        gmv_inr=("w_gmv", "sum"),
        discounts_inr=("w_discount", "sum"),
        refund_gmv_inr=("w_refund", "sum"),
        net_revenue_inr=("w_net_rev", "sum"),
        delivery_fee_inr=("w_fee", "sum"),
        rider_cost_inr=("w_rider_cost", "sum"),
        packaging_cost_inr=("w_pkg_cost", "sum"),
        variable_cm_inr=("w_var_cm", "sum"),
    )
    city_df = city_fixed.merge(city_agg, on="city", how="left").fillna(0.0)
    city_df["scenario"] = config.name
    city_df["contribution_margin_inr"] = (city_df["variable_cm_inr"] - city_df["fixed_store_cost_inr"]).round(2)
    city_df["cm_per_order_inr"] = np.where(
        city_df["orders"] > 0, (city_df["contribution_margin_inr"] / city_df["orders"]).round(2), 0.0
    )

    # Hourly breakdown
    n_active_hours = max(1, len(op_meta["active_hours"]))
    hourly_df = df.groupby("order_hour", as_index=False).agg(
        orders=("order_weight", "sum"),
        gmv_inr=("w_gmv", "sum"),
        net_revenue_inr=("w_net_rev", "sum"),
        rider_cost_inr=("w_rider_cost", "sum"),
        packaging_cost_inr=("w_pkg_cost", "sum"),
        variable_cm_inr=("w_var_cm", "sum"),
    )
    hourly_df["scenario"] = config.name
    hourly_df["fixed_store_cost_inr"] = round(fixed_store_cost / n_active_hours, 2)
    hourly_df["contribution_margin_inr"] = (hourly_df["variable_cm_inr"] - hourly_df["fixed_store_cost_inr"]).round(2)
    hourly_df["cm_per_order_inr"] = np.where(
        hourly_df["orders"] > 0, (hourly_df["contribution_margin_inr"] / hourly_df["orders"]).round(2), 0.0
    )

    # Rider capacity check (city x hour)
    n_nights = 56.0 * op_meta["days_ratio"] if config.horizon_mode == "historical_56d" else 28.0 * op_meta["days_ratio"]
    cap_df = df.groupby(["city", "order_hour"], as_index=False).agg(total_orders=("order_weight", "sum"))
    cap_df["scenario"] = config.name
    cap_df["orders_per_night_hour"] = (cap_df["total_orders"] / max(1.0, n_nights)).round(2)
    cap_df["required_riders"] = np.ceil(cap_df["orders_per_night_hour"] / float(config.rider_orders_per_hour)).astype(int)
    cap_df["available_riders"] = int(config.available_riders_per_city_hour)
    cap_df["rider_gap"] = cap_df["available_riders"] - cap_df["required_riders"]
    cap_df["capacity_status"] = np.where(cap_df["rider_gap"] < 0, "SHORTAGE", "ADEQUATE")

    # Peak riders needed across all cities in peak hour
    peak_riders_total = int(cap_df.groupby("order_hour")["required_riders"].sum().max()) if not cap_df.empty else 0

    summary = {
        "scenario": config.name,
        "cities": ", ".join(op_meta["active_cities"]),
        "operating_hours": f"{min(op_meta['active_hours']):02d}:00-{max(op_meta['active_hours'])+1:02d}:00" if op_meta["active_hours"] else "None",
        "orders": round(total_orders, 1),
        "gmv_inr": round(float(df["w_gmv"].sum()), 2),
        "discounts_inr": round(float(df["w_discount"].sum()), 2),
        "refund_impact_inr": round(float(df["w_refund_impact"].sum()), 2),
        "net_revenue_inr": round(total_net_rev, 2),
        "delivery_fee_inr": round(float(df["w_fee"].sum()), 2),
        "rider_cost_inr": round(float(df["w_rider_cost"].sum()), 2),
        "packaging_cost_inr": round(float(df["w_pkg_cost"].sum()), 2),
        "variable_cost_inr": round(total_var_cost, 2),
        "fixed_cost_inr": round(fixed_store_cost, 2),
        "variable_cm_inr": round(total_var_cm, 2),
        "contribution_margin_inr": round(total_cm, 2),
        "cm_per_order_inr": round(total_cm / total_orders, 2) if total_orders > 0 else 0.0,
        "peak_riders_required": peak_riders_total,
        "capacity_shortages": int((cap_df["capacity_status"] == "SHORTAGE").sum()),
    }
    return summary, city_df, hourly_df, cap_df
