"""Sensitivity analysis across volume, fees, rider cost, AOV, hours, and city selection."""

from typing import List, Dict
import pandas as pd


def run_sensitivity_scenarios(
    sl_night_orders: pd.DataFrame,
    store_night_cal: pd.DataFrame,
    gross_margin_rate: float = 0.22,
    packaging_cost: float = 7.0,
) -> pd.DataFrame:
    """Evaluate single-lever and structural operational scenarios on night profitability."""
    n_orders = len(sl_night_orders)
    fixed_cost = float(store_night_cal["store_night_cost_inr"].sum())
    base_var_cm = float(sl_night_orders["variable_contribution_margin"].sum())
    base_cm = base_var_cm - fixed_cost

    scenarios: List[Dict] = []

    def add_row(name: str, category: str, orders: int, var_cm: float, store_cost: float):
        cm = var_cm - store_cost
        scenarios.append({
            "scenario": name,
            "lever": category,
            "night_orders": int(orders),
            "variable_cm_inr": round(var_cm, 2),
            "store_cost_inr": round(store_cost, 2),
            "net_cm_inr": round(cm, 2),
            "cm_per_order_inr": round(cm / orders, 2) if orders > 0 else 0.0,
            "delta_vs_baseline_inr": round(cm - base_cm, 2),
        })

    add_row("Baseline (Current Night Ops)", "Baseline", n_orders, base_var_cm, fixed_cost)

    # Volume increases (+5%, +10%, +15%) holding unit economics constant
    for pct in [0.05, 0.10, 0.15]:
        add_row(f"Volume +{int(pct*100)}%", "Volume", int(round(n_orders * (1 + pct))), base_var_cm * (1 + pct), fixed_cost)

    # Delivery fee scenarios (flat fee across all night orders, ignoring elasticity)
    base_fee_total = float(sl_night_orders["delivery_fee_contribution"].sum())
    for fee in [20.0, 25.0, 30.0, 35.0]:
        new_var = base_var_cm - base_fee_total + (fee * n_orders)
        add_row(f"Flat Delivery Fee INR {int(fee)}", "Pricing", n_orders, new_var, fixed_cost)

    # Rider cost scenarios
    base_rider_total = float(sl_night_orders["rider_cost"].sum())
    for rc in [50.0, 45.0, 40.0]:
        new_var = base_var_cm + base_rider_total - (rc * n_orders)
        add_row(f"Rider Cost INR {int(rc)}/order", "Ops Cost", n_orders, new_var, fixed_cost)

    # Minimum Order Value / AOV lift scenarios (ignoring churn)
    avg_gmv = float(sl_night_orders["gmv"].mean())
    for target_aov in [550.0, 600.0, 650.0]:
        extra_margin = gross_margin_rate * max(0.0, target_aov - avg_gmv) * n_orders
        add_row(f"Target AOV INR {int(target_aov)} (MOV)", "Basket Size", n_orders, base_var_cm + extra_margin, fixed_cost)

    # Reduced hours: 00:00 - 02:00 only (assume 50% store-night cost reduction)
    h01 = sl_night_orders[sl_night_orders["order_hour"].isin([0, 1])]
    add_row("Hours 00:00-02:00 Only (50% Store Cost)", "Hours", len(h01), float(h01["variable_contribution_margin"].sum()), fixed_cost * 0.5)

    # City-specific: Bengaluru + Mumbai only
    bm = sl_night_orders[sl_night_orders["city"].isin(["Bengaluru", "Mumbai"])]
    bm_fixed = float(store_night_cal[store_night_cal["city"].isin(["Bengaluru", "Mumbai"])]["store_night_cost_inr"].sum())
    add_row("Bengaluru + Mumbai Night Ops Only", "City Footprint", len(bm), float(bm["variable_contribution_margin"].sum()), bm_fixed)

    return pd.DataFrame(scenarios)
