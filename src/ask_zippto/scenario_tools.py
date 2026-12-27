"""NightOps simulator integration tools for Ask Zippto."""

from typing import Dict, List
import pandas as pd

from config.settings import PROCESSED_DIR, RAW_FILES
from src.analytics.database import load_cost_params
from src.nightops.scenario_comparison import build_comparison_table
from src.nightops.scenario_config import ScenarioConfig
from src.nightops.scenario_engine import prepare_base_night_orders, run_scenario


def _load_sim_inputs():
    order_econ = pd.read_csv(PROCESSED_DIR / "order_economics.csv")
    cust_feat = pd.read_csv(PROCESSED_DIR / "customer_features.csv")
    stores = pd.read_csv(RAW_FILES["stores"])
    costs = load_cost_params()
    base_night = prepare_base_night_orders(order_econ, cust_feat)
    return base_night, stores, float(costs["gross_margin_on_goods"])


def run_nightops_tool(action: str, params: Dict) -> Dict:
    """Execute live NightOps scenarios via src/nightops/scenario_engine.py."""
    base_night, stores, gm = _load_sim_inputs()
    baseline_cfg = ScenarioConfig(name="A. Current Operations", delivery_fee_mode="baseline_actual")
    configs: List[ScenarioConfig] = [baseline_cfg]

    if action == "simulate_fee":
        fee = float(params.get("fee_val") or 25.0)
        configs.append(ScenarioConfig(
            name=f"Flat Delivery Fee INR {int(fee)}",
            delivery_fee_mode="flat",
            flat_delivery_fee_inr=fee,
        ))
    elif action == "compare_fees":
        for fee in [20.0, 25.0, 30.0, 35.0]:
            configs.append(ScenarioConfig(
                name=f"Flat Delivery Fee INR {int(fee)}",
                delivery_fee_mode="flat",
                flat_delivery_fee_inr=fee,
            ))
    elif action == "simulate_mov":
        mov = float(params.get("mov_val") or 550.0)
        configs.append(ScenarioConfig(name=f"MOV INR {int(mov)}", mov_threshold_inr=mov))
    elif action == "compare_movs":
        for mov in [500.0, 550.0, 600.0]:
            configs.append(ScenarioConfig(name=f"MOV INR {int(mov)}", mov_threshold_inr=mov))
    elif action == "simulate_shorter_hours":
        configs.append(ScenarioConfig(
            name="Shorter Hours (00:00-02:00)",
            operating_hours=[0, 1],
            store_cost_hour_scaling="proportional",
        ))
    elif action == "simulate_city":
        city = params.get("city") or "Bengaluru"
        configs.append(ScenarioConfig(name=f"{city} Only", cities=[city]))
    elif action == "simulate_store_cost_reduction":
        configs.append(ScenarioConfig(
            name="Store Cost Reduced to INR 1,500/night",
            store_cost_per_store_night_inr=1500.0,
        ))
    else:  # compare_best_vs_current
        configs.append(ScenarioConfig(
            name="Combined Optimal (BLR+MUM, 00-02h, Fee INR 30)",
            cities=["Bengaluru", "Mumbai"],
            operating_hours=[0, 1],
            delivery_fee_mode="flat",
            flat_delivery_fee_inr=30.0,
        ))

    summaries = []
    assumptions = []
    for cfg in configs:
        res = run_scenario(cfg, base_night, stores, gross_margin_rate=gm)
        summaries.append(res["summary"])
        assumptions.extend(res["assumptions"])

    comp_df = build_comparison_table(summaries, baseline_name="A. Current Operations")
    return {
        "comparison_df": comp_df,
        "assumptions": assumptions,
    }
