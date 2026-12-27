"""Store, Product, and Category profitability aggregation engines."""

from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List
import pandas as pd

from src.profit_intelligence.profitability_engine import _safe_pct, compute_profitability
from src.profit_intelligence.revenue_engine import CENT, sum_dec
from src.profit_intelligence.cost_engine import compute_cogs
from src.profit_intelligence.schemas import (
    CategoryProfitabilityRow,
    ProductProfitabilityRow,
    StoreProfitabilityRow,
)


def aggregate_by_store(
    tx_df: pd.DataFrame,
    op_cost_df: pd.DataFrame,
    capability_profile: Dict,
    prev_tx_df: pd.DataFrame = None,
    prev_cost_df: pd.DataFrame = None,
    comparison_label: str = None,
) -> List[StoreProfitabilityRow]:
    if tx_df.empty and (op_cost_df is None or op_cost_df.empty):
        return []

    store_ids = sorted(set(tx_df["store_id"].dropna().unique()) | (set(op_cost_df["store_id"].dropna().unique()) if not op_cost_df.empty and "store_id" in op_cost_df.columns else set()))
    rows: List[StoreProfitabilityRow] = []
    for sid in store_ids:
        s_tx = tx_df[tx_df["store_id"] == sid] if not tx_df.empty else tx_df
        s_cost = op_cost_df[op_cost_df["store_id"] == sid] if (not op_cost_df.empty and "store_id" in op_cost_df.columns) else pd.DataFrame()
        m = compute_profitability(s_tx, s_cost, capability_profile)

        delta_ns, delta_op = None, None
        if prev_tx_df is not None:
            p_tx = prev_tx_df[prev_tx_df["store_id"] == sid] if not prev_tx_df.empty else prev_tx_df
            p_cost = prev_cost_df[prev_cost_df["store_id"] == sid] if (prev_cost_df is not None and not prev_cost_df.empty and "store_id" in prev_cost_df.columns) else pd.DataFrame()
            pm = compute_profitability(p_tx, p_cost, capability_profile)
            delta_ns = (m.net_sales - pm.net_sales).quantize(CENT, rounding=ROUND_HALF_UP)
            if m.operating_profit is not None and pm.operating_profit is not None:
                delta_op = (m.operating_profit - pm.operating_profit).quantize(CENT, rounding=ROUND_HALF_UP)

        s_name = str(s_tx["store_name"].iloc[0]) if (not s_tx.empty and "store_name" in s_tx.columns) else sid
        s_city = str(s_tx["city"].iloc[0]) if (not s_tx.empty and "city" in s_tx.columns) else ""
        rows.append(StoreProfitabilityRow(
            store_id=str(sid),
            store_name=s_name,
            city=s_city,
            **m.model_dump(),
            comparison_delta_net_sales=delta_ns,
            comparison_delta_operating_profit=delta_op,
            comparison_label=comparison_label,
        ))
    return rows


def aggregate_by_product(tx_df: pd.DataFrame, capability_profile: Dict) -> List[ProductProfitabilityRow]:
    """
    Aggregate product profitability without allocating shared store fixed costs.
    Flags: HIGH_DISCOUNT (>15%), HIGH_REFUND (>5%), NEGATIVE_GROSS_PROFIT, HIGH_REV_LOW_MARGIN (<10%).
    """
    if tx_df.empty or "product_id" not in tx_df.columns:
        return []

    rows: List[ProductProfitabilityRow] = []
    for pid, grp in tx_df.groupby("product_id"):
        units = sum_dec(grp["quantity"]) if "quantity" in grp.columns else Decimal(len(grp))
        gross = sum_dec(grp["gross_amount"])
        disc = sum_dec(grp["discount_amount"]) if "discount_amount" in grp.columns else Decimal("0.00")
        ref = sum_dec(grp["refund_amount"]) if "refund_amount" in grp.columns else Decimal("0.00")
        net = (gross - disc - ref).quantize(CENT, rounding=ROUND_HALF_UP)
        cogs = compute_cogs(grp)
        gp = (net - cogs).quantize(CENT, rounding=ROUND_HALF_UP) if cogs is not None else None
        gm_pct = _safe_pct(gp, net)

        attr_var = sum_dec(grp["attributable_variable_cost"]) if "attributable_variable_cost" in grp.columns else Decimal("0.00")
        cm = (net - attr_var).quantize(CENT, rounding=ROUND_HALF_UP) if attr_var > Decimal("0.00") else None
        ppu = (gp / units).quantize(CENT, rounding=ROUND_HALF_UP) if (gp is not None and units > Decimal("0")) else None

        flags: List[str] = []
        if gross > Decimal("0.00") and (disc / gross) > Decimal("0.15"):
            flags.append("HIGH_DISCOUNT")
        if gross > Decimal("0.00") and (ref / gross) > Decimal("0.05"):
            flags.append("HIGH_REFUND")
        if gp is not None and gp < Decimal("0.00"):
            flags.append("NEGATIVE_GROSS_PROFIT")
        if gm_pct is not None and Decimal("0.00") <= gm_pct < Decimal("10.00") and net > Decimal("0.00"):
            flags.append("HIGH_REV_LOW_MARGIN")

        p_name = str(grp["product_name"].iloc[0]) if "product_name" in grp.columns else str(pid)
        cat = str(grp["category"].iloc[0]) if "category" in grp.columns else "Uncategorized"
        rows.append(ProductProfitabilityRow(
            product_id=str(pid),
            product_name=p_name,
            category=cat,
            units_sold=units,
            gross_sales=gross,
            discounts=disc,
            refunds=ref,
            net_sales=net,
            cogs=cogs,
            gross_profit=gp,
            gross_margin_pct=gm_pct,
            attributable_variable_cost=attr_var,
            contribution_margin=cm,
            profit_per_unit=ppu,
            flags=flags,
        ))
    return rows


def aggregate_by_category(tx_df: pd.DataFrame) -> List[CategoryProfitabilityRow]:
    if tx_df.empty:
        return []
    cat_col = "category" if "category" in tx_df.columns else None
    if not cat_col:
        return []

    rows: List[CategoryProfitabilityRow] = []
    for cat, grp in tx_df.groupby(cat_col):
        units = sum_dec(grp["quantity"]) if "quantity" in grp.columns else Decimal(len(grp))
        gross = sum_dec(grp["gross_amount"])
        disc = sum_dec(grp["discount_amount"]) if "discount_amount" in grp.columns else Decimal("0.00")
        ref = sum_dec(grp["refund_amount"]) if "refund_amount" in grp.columns else Decimal("0.00")
        net = (gross - disc - ref).quantize(CENT, rounding=ROUND_HALF_UP)
        cogs = compute_cogs(grp)
        gp = (net - cogs).quantize(CENT, rounding=ROUND_HALF_UP) if cogs is not None else None
        rows.append(CategoryProfitabilityRow(
            category=str(cat),
            units_sold=units,
            gross_sales=gross,
            discounts=disc,
            refunds=ref,
            net_sales=net,
            cogs=cogs,
            gross_profit=gp,
            gross_margin_pct=_safe_pct(gp, net),
        ))
    return rows
