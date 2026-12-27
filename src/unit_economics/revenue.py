"""Order-level revenue and refund margin impact calculations."""

import pandas as pd


def compute_order_revenue(df: pd.DataFrame, gross_margin_rate: float = 0.22) -> pd.DataFrame:
    """
    Calculate order-level revenue contribution components.

    Formula:
    - goods_gross_profit = gross_margin_rate * (gmv - discount)
    - gross_revenue_contribution = goods_gross_profit + delivery_fee
    - refund_margin_impact = gross_margin_rate * refunded_gmv_inr
    - net_revenue_contribution = goods_gross_profit - refund_margin_impact + delivery_fee
    """
    out = df.copy()
    out["goods_gross_profit"] = (gross_margin_rate * (out["gmv"] - out["discount"])).round(4)
    out["delivery_fee_contribution"] = out["delivery_fee"].astype(float)
    out["gross_revenue_contribution"] = (out["goods_gross_profit"] + out["delivery_fee_contribution"]).round(4)
    out["refund_margin_impact"] = (gross_margin_rate * out["refunded_gmv_inr"]).round(4)
    out["net_revenue_contribution"] = (
        out["gross_revenue_contribution"] - out["refund_margin_impact"]
    ).round(4)
    return out
