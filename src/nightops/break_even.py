"""Scenario-level break-even calculations."""

from typing import Dict
import pandas as pd


def compute_scenario_break_even(summary: Dict, op_meta: Dict, config_cost_per_sn: float) -> Dict:
    """Compute break-even orders per store-night and gap vs simulated volume."""
    orders = float(summary["orders"])
    var_cm = float(summary["variable_cm_inr"])
    total_sn = float(op_meta["total_store_nights"])
    hour_factor = float(op_meta["hour_cost_factor"])
    effective_sn_cost = float(config_cost_per_sn) * hour_factor

    var_cm_per_order = (var_cm / orders) if orders > 0 else 0.0
    orders_per_sn = (orders / total_sn) if total_sn > 0 else 0.0
    be_orders_per_sn = (effective_sn_cost / var_cm_per_order) if var_cm_per_order > 0 else float("inf")
    gap_orders_per_sn = orders_per_sn - be_orders_per_sn if var_cm_per_order > 0 else float("-inf")

    return {
        "scenario": summary["scenario"],
        "store_nights": round(total_sn, 2),
        "orders_per_store_night": round(orders_per_sn, 2),
        "var_cm_per_order_inr": round(var_cm_per_order, 2),
        "effective_store_night_cost_inr": round(effective_sn_cost, 2),
        "breakeven_orders_per_store_night": round(be_orders_per_sn, 2),
        "breakeven_gap_orders_per_store_night": round(gap_orders_per_sn, 2),
        "is_profitable": bool(summary["contribution_margin_inr"] > 0),
    }
