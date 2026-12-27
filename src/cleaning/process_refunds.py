"""Refund extraction, linkage validation, and order-level aggregation."""

from typing import Dict, Tuple
import pandas as pd


def process_refunds(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, Dict]:
    """
    Separate REFUNDED rows from order rows, validate original_order_id linkage,
    and aggregate refunds at the original order level.

    Convention:
    - `refunds_cleaned.csv` preserves `raw_gmv` (negative) and adds `refund_amount_inr` (positive = -raw_gmv).
    - `order_refunds.csv` aggregates positive `refunded_gmv_inr` by `original_order_id`.
    """
    refund_mask = df["status"] == "REFUNDED"
    refunds = df[refund_mask].copy().reset_index(drop=True)
    orders_only = df[~refund_mask].copy().reset_index(drop=True)

    refunds["refund_order_id"] = refunds["order_id"].astype(str)
    refunds["original_order_id"] = refunds["refund_order_id"].str.replace(r"-R$", "", regex=True)
    refunds["raw_gmv"] = refunds["gmv"].astype(float)
    refunds["refund_amount_inr"] = -refunds["raw_gmv"]

    valid_order_ids = set(orders_only["order_id"].astype(str))
    refunds["is_valid_linkage"] = refunds["original_order_id"].isin(valid_order_ids)
    refunds["is_orphan"] = ~refunds["is_valid_linkage"]
    refunds["is_invalid_amount"] = refunds["refund_amount_inr"] <= 0
    refunds["is_test_linked"] = refunds["is_test"].fillna(False).astype(bool)

    valid_refunds = refunds[refunds["is_valid_linkage"] & (~refunds["is_invalid_amount"])].copy()

    order_refunds = (
        valid_refunds.groupby("original_order_id", as_index=False)
        .agg(
            refund_count=("refund_order_id", "count"),
            refunded_gmv_inr=("refund_amount_inr", "sum"),
            refund_created_at_ist=("created_at_ist_iso", "max"),
        )
    )
    order_refunds["refunded_gmv_inr"] = order_refunds["refunded_gmv_inr"].round(2)

    stats = {
        "total_refund_rows": int(len(refunds)),
        "valid_refund_rows": int(len(valid_refunds)),
        "invalid_amount_refund_rows": int(refunds["is_invalid_amount"].sum()),
        "orphan_refund_rows": int(refunds["is_orphan"].sum()),
        "test_linked_refund_rows": int(refunds["is_test_linked"].sum()),
        "unique_refunded_original_orders": int(len(order_refunds)),
        "total_refunded_gmv_inr": round(float(order_refunds["refunded_gmv_inr"].sum()), 2),
        "remaining_order_rows": int(len(orders_only)),
    }
    return orders_only, refunds, order_refunds, stats
