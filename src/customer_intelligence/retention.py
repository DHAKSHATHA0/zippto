"""Customer retention summary by cohort offset and segment."""

import pandas as pd


def summarize_retention(cohorts_df: pd.DataFrame) -> pd.DataFrame:
    """Summarize average retention % by cohort_type and week_offset."""
    summary = (
        cohorts_df[cohorts_df["week_offset"] > 0]
        .groupby(["cohort_type", "week_offset"], as_index=False)
        .agg(
            total_cohort_users=("cohort_size", "sum"),
            total_retained_users=("active_customers", "sum"),
        )
    )
    summary["weighted_retention_pct"] = (
        100.0 * summary["total_retained_users"] / summary["total_cohort_users"]
    ).round(2)
    return summary
