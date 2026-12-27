"""Decimal-precise Profitability Engine (Gross Profit, Contribution Margin, Operating Profit)."""

from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Optional
import pandas as pd

from src.profit_intelligence.cost_engine import compute_cogs, compute_operating_costs
from src.profit_intelligence.revenue_engine import CENT, compute_revenue
from src.profit_intelligence.schemas import ProfitabilityMetrics


def _safe_pct(num: Optional[Decimal], denom: Decimal) -> Optional[Decimal]:
    if num is None or denom <= Decimal("0.00"):
        return None
    return ((num / denom) * Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)


def compute_profitability(
    tx_df: pd.DataFrame,
    op_cost_df: pd.DataFrame,
    capability_profile: Dict,
) -> ProfitabilityMetrics:
    """
    Compute distinct profitability metrics:
    - Net Sales = Gross Sales - Discounts - Refunds
    - Gross Profit = Net Sales - COGS
    - Contribution Margin = (Net Sales + Delivery Fees if enabled) - Variable Costs
    - Operating Profit = (Gross Profit + Delivery Fees if enabled) - Operating Expenses
    """
    rev = compute_revenue(tx_df)
    cogs = compute_cogs(tx_df)
    costs = compute_operating_costs(tx_df, op_cost_df, capability_profile)

    net_sales = rev["net_sales"]
    fee_rev = rev["delivery_fee_revenue"] if capability_profile.get("has_delivery_fees") else Decimal("0.00")

    gross_profit = (net_sales - cogs).quantize(CENT, rounding=ROUND_HALF_UP) if cogs is not None else None
    contribution_margin = (net_sales + fee_rev - costs["variable_costs"]).quantize(CENT, rounding=ROUND_HALF_UP)
    operating_profit = (
        (gross_profit + fee_rev - costs["operating_expenses"]).quantize(CENT, rounding=ROUND_HALF_UP)
        if gross_profit is not None
        else None
    )

    tx_count = int(len(tx_df))
    atv = (net_sales / Decimal(tx_count)).quantize(CENT, rounding=ROUND_HALF_UP) if tx_count > 0 else None

    return ProfitabilityMetrics(
        gross_sales=rev["gross_sales"],
        discounts=rev["discounts"],
        refunds=rev["refunds"],
        net_sales=net_sales,
        cogs=cogs,
        gross_profit=gross_profit,
        gross_margin_pct=_safe_pct(gross_profit, net_sales),
        variable_costs=costs["variable_costs"],
        fixed_costs=costs["fixed_costs"],
        operating_expenses=costs["operating_expenses"],
        contribution_margin=contribution_margin,
        contribution_margin_pct=_safe_pct(contribution_margin, net_sales),
        operating_profit=operating_profit,
        operating_profit_pct=_safe_pct(operating_profit, net_sales),
        transaction_count=tx_count,
        average_transaction_value=atv,
    )
