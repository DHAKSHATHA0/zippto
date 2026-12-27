"""Daily and weekly demand aggregation with return separation and stockout handling."""

from typing import List
import pandas as pd


def aggregate_demand(
    tx_df: pd.DataFrame,
    inv_df: pd.DataFrame = None,
    group_cols: List[str] = None,
    freq: str = "D",
) -> pd.DataFrame:
    """
    Aggregate demand at Business (group_cols=[]), Store (['store_id']),
    Product (['product_id']), or Category (['category']) level.
    Separates gross_units_sold, returned_units, net_units_sold, revenue, transaction_count,
    and marks `is_stockout_day` when inventory_snapshots shows available_quantity <= 0.
    """
    if tx_df.empty:
        return pd.DataFrame()

    group_cols = list(group_cols or [])
    work = tx_df.copy()
    ts = pd.to_datetime(work["transaction_timestamp"], errors="coerce")
    work = work[~ts.isna()].copy()
    ts = ts[~ts.isna()]

    if freq == "W":
        work["date"] = ts.dt.to_period("W").apply(lambda p: p.start_time).dt.strftime("%Y-%m-%d")
    else:
        work["date"] = ts.dt.strftime("%Y-%m-%d")

    qty = pd.to_numeric(work.get("quantity", 1), errors="coerce").fillna(0.0)
    status = work["status"].astype(str).str.upper() if "status" in work.columns else pd.Series("COMPLETED", index=work.index)
    is_return = status.isin(["RETURNED", "REFUNDED"])
    is_cancel = status == "CANCELLED"

    work["_gross_units"] = qty.where(~(is_return | is_cancel), 0.0)
    work["_returned_units"] = qty.where(is_return, 0.0)
    work["_net_units"] = work["_gross_units"] - work["_returned_units"]
    work["_revenue"] = pd.to_numeric(work.get("net_amount", work.get("gross_amount", 0.0)), errors="coerce").fillna(0.0)

    by_cols = group_cols + ["date"]
    agg = (
        work.groupby(by_cols, as_index=False)
        .agg(
            gross_units_sold=("_gross_units", "sum"),
            returned_units=("_returned_units", "sum"),
            net_units_sold=("_net_units", "sum"),
            revenue=("_revenue", "sum"),
            transaction_count=("transaction_id", "count"),
        )
        .sort_values(by_cols)
        .reset_index(drop=True)
    )

    # Fill missing calendar dates at business level (or single-series) for daily continuity
    if freq == "D" and not group_cols and not agg.empty:
        full_dates = pd.date_range(agg["date"].min(), agg["date"].max(), freq="D").strftime("%Y-%m-%d")
        agg = pd.DataFrame({"date": full_dates}).merge(agg, on="date", how="left").fillna(0.0)
        agg["transaction_count"] = agg["transaction_count"].astype(int)

    # Stockout flagging from inventory_snapshots
    agg["is_stockout_day"] = False
    if inv_df is not None and not inv_df.empty and "snapshot_timestamp" in inv_df.columns:
        inv = inv_df.copy()
        inv["date"] = pd.to_datetime(inv["snapshot_timestamp"], errors="coerce").dt.strftime("%Y-%m-%d")
        inv["avail"] = pd.to_numeric(inv["available_quantity"], errors="coerce").fillna(0.0)
        inv_zero = inv[inv["avail"] <= 0]
        join_cols = [c for c in group_cols if c in inv_zero.columns] + ["date"]
        if join_cols and not inv_zero.empty:
            so_keys = inv_zero[join_cols].drop_duplicates().assign(_so=True)
            agg = agg.merge(so_keys, on=join_cols, how="left")
            agg["is_stockout_day"] = agg["_so"].fillna(False).astype(bool)
            agg = agg.drop(columns=["_so"])

    return agg
