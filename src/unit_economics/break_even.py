"""Break-even analysis for night delivery operations by city and overall."""

import pandas as pd


def compute_break_even(
    sl_night_orders: pd.DataFrame,
    store_night_cal: pd.DataFrame,
    gross_margin_rate: float = 0.22,
    packaging_cost: float = 7.0,
    night_store_cost: float = 2300.0,
) -> pd.DataFrame:
    """
    Calculate break-even metrics per city and overall for Night operations (since launch):
    - Current orders, variable CM/order, fixed store-night cost, total CM
    - Break-even orders per store-night (at current variable CM/order)
    - Required AOV (at current order volume, fee, and rider cost)
    - Required delivery fee (at current order volume, AOV, and rider cost)
    - Maximum sustainable rider cost per order (at current volume, AOV, and fee)
    """
    rows = []
    groups = [("All Cities", sl_night_orders, store_night_cal)]
    for city in sorted(sl_night_orders["city"].unique()):
        groups.append((
            city,
            sl_night_orders[sl_night_orders["city"] == city],
            store_night_cal[store_night_cal["city"] == city],
        ))

    for name, df_c, cal_c in groups:
        n_orders = int(len(df_c))
        n_store_nights = int(len(cal_c))
        fixed_cost = float(cal_c["store_night_cost_inr"].sum())
        orders_per_store_night = n_orders / n_store_nights

        avg_gmv = float(df_c["gmv"].mean())
        avg_discount = float(df_c["discount"].mean())
        avg_refund = float(df_c["refunded_gmv_inr"].mean())
        avg_fee = float(df_c["delivery_fee_contribution"].mean())
        avg_rider = float(df_c["rider_cost"].mean())

        var_cm_per_order = float(df_c["variable_contribution_margin"].mean())
        total_cm = float(df_c["variable_contribution_margin"].sum()) - fixed_cost
        fixed_per_order = fixed_cost / n_orders

        # 1. Break-even orders per store-night
        be_orders_per_sn = (night_store_cost / var_cm_per_order) if var_cm_per_order > 0 else float("inf")
        volume_gap_pct = ((be_orders_per_sn / orders_per_store_night) - 1.0) * 100.0 if var_cm_per_order > 0 else float("inf")

        # 2. Required additional CM per order to break even at current volume
        shortfall_per_order = -total_cm / n_orders  # positive if losing money
        required_fee_delta = shortfall_per_order
        required_delivery_fee = avg_fee + required_fee_delta
        required_aov = avg_gmv + (shortfall_per_order / gross_margin_rate)
        max_rider_cost = avg_rider - shortfall_per_order

        rows.append({
            "city": name,
            "night_orders": n_orders,
            "store_nights": n_store_nights,
            "orders_per_store_night": round(orders_per_store_night, 2),
            "avg_gmv_inr": round(avg_gmv, 2),
            "avg_delivery_fee_inr": round(avg_fee, 2),
            "avg_rider_cost_inr": round(avg_rider, 2),
            "var_cm_per_order_inr": round(var_cm_per_order, 2),
            "fixed_cost_per_order_inr": round(fixed_per_order, 2),
            "net_cm_per_order_inr": round(total_cm / n_orders, 2),
            "total_night_cm_inr": round(total_cm, 2),
            "breakeven_orders_per_store_night": round(be_orders_per_sn, 2),
            "required_volume_increase_pct": round(volume_gap_pct, 2),
            "required_aov_inr": round(required_aov, 2),
            "required_delivery_fee_inr": round(required_delivery_fee, 2),
            "max_sustainable_rider_cost_inr": round(max_rider_cost, 2),
        })

    return pd.DataFrame(rows)
