"""Build the delivered-only analytical_orders table with time, refund, and cost features."""

from typing import Dict, Tuple
import pandas as pd

from config.settings import LAUNCH_DATE_IST


def build_analytics_table(
    cleaned_orders: pd.DataFrame,
    order_refunds: pd.DataFrame,
    stores: pd.DataFrame,
    experiment: pd.DataFrame,
    cost_rider_by_hour: pd.DataFrame,
) -> Tuple[pd.DataFrame, Dict]:
    """
    Filter to DELIVERED orders and enrich with IST time features,
    linked refund aggregations, store night_enabled flag, experiment group,
    and hourly rider cost.
    """
    delivered_mask = cleaned_orders["status"] == "DELIVERED"
    df = cleaned_orders[delivered_mask].copy().reset_index(drop=True)
    cancelled_count = int((cleaned_orders["status"] == "CANCELLED").sum())

    # Link refunds (no row multiplication: order_refunds is unique on original_order_id)
    df = df.merge(
        order_refunds[["original_order_id", "refund_count", "refunded_gmv_inr"]],
        left_on="order_id",
        right_on="original_order_id",
        how="left",
    ).drop(columns=["original_order_id"])

    df["refund_count"] = df["refund_count"].fillna(0).astype(int)
    df["refunded_gmv_inr"] = df["refunded_gmv_inr"].fillna(0.0).astype(float)
    df["has_refund"] = df["refund_count"] > 0
    df["net_gmv"] = (df["gmv"] - df["refunded_gmv_inr"]).round(2)

    # IST time attributes
    ts = df["created_at_ist"]
    launch_ts = pd.Timestamp(LAUNCH_DATE_IST)
    week1_start = pd.Timestamp("2026-08-03 00:00:00+05:30")

    df["order_date"] = ts.dt.strftime("%Y-%m-%d")
    df["order_hour"] = ts.dt.hour.astype(int)
    df["is_night"] = df["order_hour"] < 4
    df["day_night"] = df["is_night"].map({True: "Night", False: "Day"})
    df["is_since_launch"] = ts >= launch_ts
    df["week_number"] = (((ts - week1_start).dt.days // 7) + 1).astype(int)
    df["is_on_time"] = df["delivered_minutes"] <= df["promised_minutes"]

    # Enrich with store, experiment, and rider cost
    df = df.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
    df = df.merge(experiment[["customer_id", "experiment_group"]], on="customer_id", how="left")
    df = df.merge(
        cost_rider_by_hour[["hour", "rider_cost_per_order"]],
        left_on="order_hour",
        right_on="hour",
        how="left",
    ).drop(columns=["hour"])

    stats = {
        "cleaned_orders_input": int(len(cleaned_orders)),
        "cancelled_orders_excluded_from_analytical": cancelled_count,
        "analytical_delivered_orders": int(len(df)),
        "since_launch_orders": int(df["is_since_launch"].sum()),
        "pre_launch_orders": int((~df["is_since_launch"]).sum()),
        "night_orders_since_launch": int((df["is_since_launch"] & df["is_night"]).sum()),
        "day_orders_since_launch": int((df["is_since_launch"] & (~df["is_night"])).sum()),
        "gross_gmv_inr": round(float(df["gmv"].sum()), 2),
        "refunded_gmv_inr": round(float(df["refunded_gmv_inr"].sum()), 2),
        "net_gmv_inr": round(float(df["net_gmv"].sum()), 2),
    }
    return df, stats
