"""Deterministic deduplication of raw order records by order_id."""

from typing import Dict, Tuple
import pandas as pd

BUSINESS_ATTR_COLS = [
    "customer_id",
    "store_id",
    "rider_id",
    "status",
    "gmv",
    "discount",
    "delivery_fee",
    "is_test",
]


def deduplicate_orders(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, Dict]:
    """
    Investigate and remove duplicate order_id rows deterministically.

    Rule:
    1. Verify business attribute consistency within each duplicate order_id group.
    2. Prefer 'app' over 'legacy_pos' (native IST source), then preserve earliest row order.
    3. Log all removed duplicate rows with exclusion_reason='duplicate_order_id'.
    """
    work = df.copy()
    work["_orig_idx"] = range(len(work))

    dup_group_mask = work.duplicated(subset=["order_id"], keep=False)
    dup_groups = work[dup_group_mask]

    duplicate_order_ids = int(dup_groups["order_id"].nunique())
    rows_in_duplicate_groups = int(dup_group_mask.sum())
    test_rows_in_duplicate_groups = int(dup_groups["is_test"].sum())

    # Check attribute consistency across duplicate order_ids
    attr_mismatch_groups = 0
    if not dup_groups.empty:
        grouped_nunique = dup_groups.groupby("order_id")[BUSINESS_ATTR_COLS].nunique(dropna=False)
        attr_mismatch_groups = int((grouped_nunique > 1).any(axis=1).sum())
        if attr_mismatch_groups > 0:
            raise ValueError(
                f"Found {attr_mismatch_groups} duplicate order_id groups with mismatched business attributes!"
            )

    # Deterministic preference: 'app' (0) before 'legacy_pos' (1), then original file order
    source_rank = work["source_system"].map({"app": 0, "legacy_pos": 1}).fillna(2)
    work["_source_rank"] = source_rank
    work = work.sort_values(["order_id", "_source_rank", "_orig_idx"], kind="mergesort")

    keep_mask = ~work.duplicated(subset=["order_id"], keep="first")
    deduped = work[keep_mask].sort_values("_orig_idx").drop(columns=["_orig_idx", "_source_rank"]).reset_index(drop=True)
    removed = work[~keep_mask].sort_values("_orig_idx").drop(columns=["_orig_idx", "_source_rank"]).reset_index(drop=True)
    removed["exclusion_reason"] = "duplicate_order_id"

    stats = {
        "original_rows": int(len(df)),
        "duplicate_order_ids": duplicate_order_ids,
        "rows_in_duplicate_groups": rows_in_duplicate_groups,
        "extra_duplicate_rows_removed": int(len(removed)),
        "extra_duplicate_rows_removed_by_status": {
            str(k): int(v) for k, v in removed["status"].value_counts(dropna=False).to_dict().items()
        },
        "test_rows_in_duplicate_groups": test_rows_in_duplicate_groups,
        "extra_duplicate_test_rows_removed": int(removed["is_test"].sum()),
        "attribute_mismatch_groups": attr_mismatch_groups,
        "final_rows": int(len(deduped)),
    }
    return deduped, removed, stats
