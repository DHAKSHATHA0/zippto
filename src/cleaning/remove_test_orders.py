"""Test order identification and exclusion."""

from typing import Dict, Tuple
import pandas as pd


def remove_test_orders(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, Dict]:
    """
    Exclude rows where is_test == True from business analytics.

    Returns (non_test_df, excluded_test_df, stats).
    """
    is_test_mask = df["is_test"].fillna(False).astype(bool)
    excluded = df[is_test_mask].copy().reset_index(drop=True)
    excluded["exclusion_reason"] = "test_order"

    kept = df[~is_test_mask].copy().reset_index(drop=True)

    stats = {
        "input_rows": int(len(df)),
        "test_rows_excluded": int(len(excluded)),
        "unique_test_order_ids": int(excluded["order_id"].nunique()),
        "test_rows_by_status": {
            str(k): int(v) for k, v in excluded["status"].value_counts(dropna=False).to_dict().items()
        },
        "final_non_test_rows": int(len(kept)),
    }
    return kept, excluded, stats
