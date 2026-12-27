"""Decimal-precise Cost Engine (COGS, Variable Operating Costs, Fixed Operating Costs)."""

from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Optional
import pandas as pd

from src.profit_intelligence.metric_registry import COST_CATEGORY_CLASSIFICATION
from src.profit_intelligence.revenue_engine import CENT, sum_dec


def compute_cogs(tx_df: pd.DataFrame) -> Optional[Decimal]:
    """
    COGS = sum(quantity * unit_cost).
    Returns None if any transaction is missing quantity or unit_cost (never silently zeros out).
    """
    if tx_df.empty:
        return Decimal("0.00")
    if "unit_cost" not in tx_df.columns or "quantity" not in tx_df.columns:
        return None
    if tx_df["unit_cost"].isna().any() or tx_df["quantity"].isna().any():
        return None

    total = Decimal("0.00")
    for q, uc in zip(tx_df["quantity"], tx_df["unit_cost"]):
        total += Decimal(str(q)) * Decimal(str(uc))
    return total.quantize(CENT, rounding=ROUND_HALF_UP)


def compute_operating_costs(
    tx_df: pd.DataFrame,
    op_cost_df: pd.DataFrame,
    capability_profile: Dict,
) -> Dict[str, Decimal]:
    """
    Compute Variable Costs and Fixed Costs separately without double-counting.
    - Transaction-level variable costs (packaging, rider/delivery) are included ONLY if capability_profile enables them.
    - Store/period operating_costs rows are classified via COST_CATEGORY_CLASSIFICATION.
    """
    var_total = Decimal("0.00")
    fixed_total = Decimal("0.00")

    if not tx_df.empty:
        if capability_profile.get("has_rider_costs") and "rider_cost" in tx_df.columns:
            var_total += sum_dec(tx_df["rider_cost"])
        if capability_profile.get("has_packaging_costs") and "packaging_cost" in tx_df.columns:
            var_total += sum_dec(tx_df["packaging_cost"])
        if "attributable_variable_cost" in tx_df.columns:
            var_total += sum_dec(tx_df["attributable_variable_cost"])

    if op_cost_df is not None and not op_cost_df.empty:
        for _, row in op_cost_df.iterrows():
            cat = str(row.get("cost_category", "other")).lower().strip()
            amt = Decimal(str(row["amount"])) if pd.notna(row["amount"]) else Decimal("0.00")
            cost_type = str(row.get("cost_type") or COST_CATEGORY_CLASSIFICATION.get(cat, "FIXED")).upper()
            if cost_type == "VARIABLE":
                var_total += amt
            else:
                fixed_total += amt

    var_total = var_total.quantize(CENT, rounding=ROUND_HALF_UP)
    fixed_total = fixed_total.quantize(CENT, rounding=ROUND_HALF_UP)
    return {
        "variable_costs": var_total,
        "fixed_costs": fixed_total,
        "operating_expenses": (var_total + fixed_total).quantize(CENT, rounding=ROUND_HALF_UP),
    }
