"""Daily and monthly profitability trend engine with period-completeness flags."""

from typing import Dict, List
import pandas as pd

from src.profit_intelligence.profitability_engine import compute_profitability
from src.profit_intelligence.schemas import TrendPoint


def compute_trends(
    tx_df: pd.DataFrame,
    op_cost_df: pd.DataFrame,
    capability_profile: Dict,
    granularity: str = "daily",
) -> List[TrendPoint]:
    if tx_df.empty or "transaction_timestamp" not in tx_df.columns:
        return []

    work = tx_df.copy()
    ts = pd.to_datetime(work["transaction_timestamp"], errors="coerce")
    work = work[~ts.isna()].copy()
    ts = ts[~ts.isna()]
    work["_period"] = ts.dt.strftime("%Y-%m" if granularity == "monthly" else "%Y-%m-%d")

    costs_work = op_cost_df.copy() if op_cost_df is not None and not op_cost_df.empty else pd.DataFrame()
    if not costs_work.empty and "effective_date" in costs_work.columns:
        c_ts = pd.to_datetime(costs_work["effective_date"], errors="coerce")
        costs_work["_period"] = c_ts.dt.strftime("%Y-%m" if granularity == "monthly" else "%Y-%m-%d")

    # Flag incomplete monthly periods (fewer than 28 days observed in that month)
    days_per_month = {}
    if granularity == "monthly":
        days_per_month = ts.dt.date.groupby(work["_period"]).nunique().to_dict()

    points: List[TrendPoint] = []
    for period in sorted(work["_period"].unique()):
        p_tx = work[work["_period"] == period]
        p_cost = costs_work[costs_work["_period"] == period] if (not costs_work.empty and "_period" in costs_work.columns) else pd.DataFrame()
        m = compute_profitability(p_tx, p_cost, capability_profile)
        is_complete = True if granularity == "daily" else (days_per_month.get(period, 0) >= 28)
        points.append(TrendPoint(
            period=period,
            gross_sales=m.gross_sales,
            net_sales=m.net_sales,
            gross_profit=m.gross_profit,
            contribution_margin=m.contribution_margin,
            operating_profit=m.operating_profit,
            transaction_count=m.transaction_count,
            is_complete_period=is_complete,
        ))
    return points
