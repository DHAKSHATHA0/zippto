"""Store-night calendar and operating cost allocation."""

from typing import Tuple
import pandas as pd


def build_store_night_calendar(
    stores_df: pd.DataFrame,
    night_orders_df: pd.DataFrame,
    start_date: str = "2026-09-28",
    end_date: str = "2026-11-22",
    night_store_cost: float = 2300.0,
) -> pd.DataFrame:
    """
    Build a complete store-night calendar for all night-enabled stores across all
    operating nights since launch, including zero-order store-nights without division-by-zero.
    """
    night_stores = stores_df[stores_df["night_enabled"].astype(bool)][["store_id", "city"]].copy()
    dates = pd.date_range(start=start_date, end=end_date, freq="D").strftime("%Y-%m-%d")
    cal = night_stores.merge(pd.DataFrame({"order_date": dates}), how="cross")

    counts = (
        night_orders_df.groupby(["store_id", "order_date"], as_index=False)
        .agg(night_orders=("order_id", "count"))
    )
    cal = cal.merge(counts, on=["store_id", "order_date"], how="left")
    cal["night_orders"] = cal["night_orders"].fillna(0).astype(int)
    cal["store_night_cost_inr"] = float(night_store_cost)
    cal["allocated_cost_per_order_inr"] = cal.apply(
        lambda r: round(r["store_night_cost_inr"] / r["night_orders"], 4) if r["night_orders"] > 0 else 0.0,
        axis=1,
    )
    cal["is_zero_order_night"] = cal["night_orders"] == 0
    return cal.sort_values(["order_date", "city", "store_id"]).reset_index(drop=True)


def allocate_order_costs(
    df: pd.DataFrame,
    store_night_cal: pd.DataFrame,
    packaging_cost: float = 7.0,
) -> pd.DataFrame:
    """
    Attach rider_cost, packaging_cost, and allocated_night_store_cost to every order.
    Day orders and pre-launch orders receive allocated_night_store_cost = 0.0.
    """
    out = df.copy()
    out["rider_cost"] = out["rider_cost_per_order"].astype(float)
    out["packaging_cost"] = float(packaging_cost)

    sn_lookup = store_night_cal[["store_id", "order_date", "allocated_cost_per_order_inr"]].copy()
    out = out.merge(sn_lookup, on=["store_id", "order_date"], how="left")

    is_post_launch_night = out["is_since_launch"].astype(bool) & out["is_night"].astype(bool)
    out["allocated_night_store_cost"] = 0.0
    out.loc[is_post_launch_night, "allocated_night_store_cost"] = (
        out.loc[is_post_launch_night, "allocated_cost_per_order_inr"].fillna(0.0)
    )
    out = out.drop(columns=["allocated_cost_per_order_inr"])
    return out
