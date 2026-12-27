"""Conservative / Base / Optimistic sensitivity sweeps across uncertain NightOps assumptions."""

from typing import List
import pandas as pd

from src.nightops.scenario_config import ScenarioConfig
from src.nightops.scenario_engine import run_scenario


def run_nightops_sensitivity(
    base_night_orders: pd.DataFrame,
    stores_df: pd.DataFrame,
    gross_margin_rate: float = 0.22,
) -> pd.DataFrame:
    """Evaluate conservative, base, and optimistic cases across key uncertain levers."""
    specs: List[tuple] = []

    for case in ["conservative", "base", "optimistic"]:
        specs.append((
            f"Delivery Fee INR 30 ({case})",
            "Delivery Fee Elasticity",
            case,
            ScenarioConfig(name=f"Fee30_{case}", delivery_fee_mode="flat", flat_delivery_fee_inr=30.0, assumption_case=case),
        ))
        specs.append((
            f"MOV INR 600 ({case})",
            "MOV Retention & AOV Uplift",
            case,
            ScenarioConfig(name=f"MOV600_{case}", mov_threshold_inr=600.0, assumption_case=case),
        ))

    for label, case, rc in [("Rider Cost INR 52 (conservative)", "conservative", 52.0),
                            ("Rider Cost INR 48 (base)", "base", 48.0),
                            ("Rider Cost INR 42 (optimistic)", "optimistic", 42.0)]:
        specs.append((
            label,
            "Rider Cost per Order",
            case,
            ScenarioConfig(name=label, rider_cost_per_order_inr=rc),
        ))

    for label, case, sc in [("Store Cost INR 2,500 (conservative)", "conservative", 2500.0),
                            ("Store Cost INR 2,000 (base)", "base", 2000.0),
                            ("Store Cost INR 1,500 (optimistic)", "optimistic", 1500.0)]:
        specs.append((
            label,
            "Night Store Operating Cost",
            case,
            ScenarioConfig(name=label, store_cost_per_store_night_inr=sc),
        ))

    rows = []
    for label, lever, case, cfg in specs:
        res = run_scenario(cfg, base_night_orders, stores_df, gross_margin_rate=gross_margin_rate)
        s = res["summary"]
        rows.append({
            "sensitivity_test": label,
            "lever": lever,
            "case": case,
            "orders": s["orders"],
            "net_revenue_inr": s["net_revenue_inr"],
            "fixed_cost_inr": s["fixed_cost_inr"],
            "contribution_margin_inr": s["contribution_margin_inr"],
            "cm_per_order_inr": s["cm_per_order_inr"],
            "is_profitable": s["is_profitable"],
        })

    return pd.DataFrame(rows)
