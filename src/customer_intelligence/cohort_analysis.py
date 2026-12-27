"""Weekly customer cohort analysis."""

import pandas as pd


def build_weekly_cohorts(sl_orders_df: pd.DataFrame, cust_seg_df: pd.DataFrame) -> pd.DataFrame:
    """
    Build weekly cohort retention table for post-launch weeks (Weeks 9-16)
    overall and by customer segment (Night-Only, Day-Only, Hybrid).
    """
    merged = sl_orders_df[["customer_id", "week_number", "is_night"]].merge(
        cust_seg_df[["customer_id", "segment"]], on="customer_id", how="left"
    )

    def _cohort_table(sub_df: pd.DataFrame, cohort_type: str) -> pd.DataFrame:
        first_wk = sub_df.groupby("customer_id", as_index=False)["week_number"].min().rename(columns={"week_number": "cohort_week"})
        sizes = first_wk.groupby("cohort_week", as_index=False)["customer_id"].count().rename(columns={"customer_id": "cohort_size"})
        act = (
            sub_df.merge(first_wk, on="customer_id")
            .assign(week_offset=lambda x: x["week_number"] - x["cohort_week"])
            .groupby(["cohort_week", "week_offset"], as_index=False)["customer_id"]
            .nunique()
            .rename(columns={"customer_id": "active_customers"})
        )
        res = act.merge(sizes, on="cohort_week")
        res["retention_pct"] = (100.0 * res["active_customers"] / res["cohort_size"]).round(2)
        res["cohort_type"] = cohort_type
        return res

    frames = [_cohort_table(merged, "All Customers")]
    frames.append(_cohort_table(merged[merged["is_night"].astype(bool)], "Night Orders Only"))
    for seg in ["Hybrid", "Day-Only", "Night-Only"]:
        frames.append(_cohort_table(merged[merged["segment"] == seg], f"Segment: {seg}"))

    return pd.concat(frames, ignore_index=True)
