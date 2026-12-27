"""Thin compatibility wrapper delegating to the unified evaluate_inventory_intelligence engine."""

from datetime import datetime
from typing import Dict, Optional
import pandas as pd

from src.stockout_intelligence.inventory_intelligence import evaluate_inventory_intelligence
from src.stockout_intelligence.schemas import StockoutSummary


def evaluate_stockout_risks(
    tx_df: pd.DataFrame,
    inv_df: pd.DataFrame,
    business_id: str,
    currency: str = "INR",
    gross_margin_rate: float = 0.25,
    default_lead_time_days: Optional[float] = None,
    default_safety_stock_days: float = 2.0,
    reference_time: Optional[datetime] = None,
    store_id: Optional[str] = None,
    product_id: Optional[str] = None,
    category: Optional[str] = None,
    risk_level: Optional[str] = None,
) -> Dict:
    """Delegate to unified inventory intelligence engine (single source of truth)."""
    res = evaluate_inventory_intelligence(
        tx_df=tx_df,
        inv_df=inv_df,
        business_id=business_id,
        currency=currency,
        gross_margin_rate=gross_margin_rate,
        default_lead_time_days=default_lead_time_days,
        default_safety_stock_days=default_safety_stock_days,
        reference_time=reference_time,
        store_id=store_id,
        product_id=product_id,
        category=category,
        risk_level=risk_level,
    )
    items = res["items"]
    full_sum = res["summary"]
    summary = StockoutSummary(
        business_id=full_sum.business_id,
        currency=full_sum.currency,
        total_sku_store_pairs=full_sum.total_sku_store_pairs,
        counts_by_risk_level=full_sum.counts_by_risk_level,
        total_estimated_lost_sales=full_sum.total_estimated_lost_sales,
        total_estimated_lost_gross_profit=round(sum(i.estimated_lost_gross_profit or 0.0 for i in items), 2),
        total_estimated_lost_contribution_margin=round(sum(i.estimated_lost_contribution_margin or 0.0 for i in items), 2),
    )
    return {"summary": summary, "items": items}
