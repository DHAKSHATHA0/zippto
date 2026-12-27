"""Decimal-precise Revenue Engine (Gross Sales, Discounts, Refunds, Net Sales)."""

from decimal import Decimal, ROUND_HALF_UP
from typing import Dict
import pandas as pd

CENT = Decimal("0.01")


def to_dec(val) -> Decimal:
    if pd.isna(val):
        return Decimal("0.00")
    return Decimal(str(val)).quantize(CENT, rounding=ROUND_HALF_UP)


def sum_dec(series: pd.Series) -> Decimal:
    if series is None or series.empty:
        return Decimal("0.00")
    total = Decimal("0.00")
    for v in series.dropna():
        total += Decimal(str(v))
    return total.quantize(CENT, rounding=ROUND_HALF_UP)


def compute_revenue(tx_df: pd.DataFrame) -> Dict[str, Decimal]:
    """
    Calculate revenue components using Decimal arithmetic without double-counting:
    - gross_sales: sum of valid gross_amount before discounts/refunds
    - discounts: sum of discount_amount
    - refunds: sum of refund_amount
    - net_sales: gross_sales - discounts - refunds
    """
    if tx_df.empty:
        return {
            "gross_sales": Decimal("0.00"),
            "discounts": Decimal("0.00"),
            "refunds": Decimal("0.00"),
            "net_sales": Decimal("0.00"),
            "delivery_fee_revenue": Decimal("0.00"),
        }

    gross = sum_dec(tx_df["gross_amount"]) if "gross_amount" in tx_df.columns else Decimal("0.00")
    discounts = sum_dec(tx_df["discount_amount"]) if "discount_amount" in tx_df.columns else Decimal("0.00")
    refunds = sum_dec(tx_df["refund_amount"]) if "refund_amount" in tx_df.columns else Decimal("0.00")
    delivery_fees = sum_dec(tx_df["delivery_fee"]) if "delivery_fee" in tx_df.columns else Decimal("0.00")

    net_sales = (gross - discounts - refunds).quantize(CENT, rounding=ROUND_HALF_UP)
    return {
        "gross_sales": gross,
        "discounts": discounts,
        "refunds": refunds,
        "net_sales": net_sales,
        "delivery_fee_revenue": delivery_fees,
    }
