"""Simulation bridge reusing NightOps Scenario Engine and Phase 12.1 Profitability Engine."""

from decimal import Decimal
from typing import Dict
import pandas as pd
from sqlalchemy.orm import Session

from backend.core.tenant_context import TenantContext
from backend.database.models import ActionRecommendation
from config.settings import PROCESSED_DIR, RAW_FILES
from src.nightops.scenario_config import ScenarioConfig
from src.nightops.scenario_engine import prepare_base_night_orders, run_scenario
from src.profit_intelligence.data_adapter import load_tenant_financial_frames
from src.profit_intelligence.profitability_engine import compute_profitability


def simulate_recommendation(db: Session, ctx: TenantContext, rec: ActionRecommendation) -> Dict:
    """
    Simulate the expected impact of a recommendation before human approval:
    - For Demo tenant (`is_demo=True`): invokes `src/nightops/scenario_engine.py`.
    - For Retail tenants (`is_demo=False`): invokes `src/profit_intelligence/profitability_engine.py`
      over a counterfactual copy of that tenant's isolated DataFrame.
    """
    if ctx.is_demo:
        order_econ = pd.read_csv(PROCESSED_DIR / "order_economics.csv")
        cust_feat = pd.read_csv(PROCESSED_DIR / "customer_features.csv")
        stores = pd.read_csv(RAW_FILES["stores"])
        base_night = prepare_base_night_orders(order_econ, cust_feat)

        base_res = run_scenario(ScenarioConfig(name="Baseline"), base_night, stores)
        if rec.action_type == "ADJUST_STORE_OPERATING_STRATEGY":
            cfg = ScenarioConfig(
                name=rec.title[:60],
                cities=["Bengaluru", "Mumbai"],
                operating_hours=[0, 1],
                delivery_fee_mode="flat",
                flat_delivery_fee_inr=30.0,
            )
        elif rec.action_type == "ADJUST_PRODUCT_PRICING":
            cfg = ScenarioConfig(name="Flat Delivery Fee INR 30", delivery_fee_mode="flat", flat_delivery_fee_inr=30.0)
        else:
            cfg = ScenarioConfig(name="Shorter Hours 00-02", operating_hours=[0, 1])

        sim_res = run_scenario(cfg, base_night, stores)
        bs, ss = base_res["summary"], sim_res["summary"]
        return {
            "engine": "NightOps Scenario Engine (Reused)",
            "is_simulated": True,
            "baseline": {
                "orders": bs["orders"],
                "net_revenue": bs["net_revenue_inr"],
                "contribution_margin": bs["contribution_margin_inr"],
            },
            "simulated": {
                "orders": ss["orders"],
                "net_revenue": ss["net_revenue_inr"],
                "contribution_margin": ss["contribution_margin_inr"],
            },
            "delta_contribution_margin": round(ss["contribution_margin_inr"] - bs["contribution_margin_inr"], 2),
            "assumptions": sim_res["assumptions"],
            "uncertainty_note": "Simulated scenario estimate; relies on documented fee elasticity and hourly share assumptions.",
        }

    # Retail tenant counterfactual via Phase 12.1 profitability_engine
    tx, op_costs, profile, currency, _ = load_tenant_financial_frames(db, ctx)
    if tx.empty:
        return {
            "engine": "Profitability Engine (Reused)",
            "is_simulated": True,
            "status": "INSUFFICIENT_DATA",
            "uncertainty_note": "No sales transactions available to simulate.",
        }

    base_m = compute_profitability(tx, op_costs, profile)
    sim_tx = tx.copy()
    sim_costs = op_costs.copy()
    assumption_note = ""

    if rec.action_type == "REDUCE_EXCESSIVE_DISCOUNTING" and "discount_amount" in sim_tx.columns:
        # Cap discounts at 10% of gross_amount (assuming 95% volume retention)
        gross = pd.to_numeric(sim_tx["gross_amount"], errors="coerce").fillna(0.0)
        disc = pd.to_numeric(sim_tx["discount_amount"], errors="coerce").fillna(0.0)
        sim_tx["discount_amount"] = disc.clip(upper=gross * 0.10)
        assumption_note = "Assumes capping discounts at 10% of gross_amount with 100% baseline volume (sensitivity check recommended)."
    elif rec.action_type == "INVESTIGATE_OPERATING_COSTS" and not sim_costs.empty:
        sim_costs["amount"] = pd.to_numeric(sim_costs["amount"], errors="coerce").fillna(0.0) * 0.90
        assumption_note = "Assumes 10% reduction in operating expenses through store cost optimization."
    elif rec.action_type == "REVIEW_UNPROFITABLE_PRODUCT" and rec.product_id and "gross_amount" in sim_tx.columns:
        mask = sim_tx["product_id"].astype(str) == str(rec.product_id)
        sim_tx.loc[mask, "gross_amount"] = pd.to_numeric(sim_tx.loc[mask, "gross_amount"], errors="coerce") * 1.10
        assumption_note = f"Assumes +10% price adjustment on product {rec.product_id} with zero elasticity."
    else:
        assumption_note = "Baseline counterfactual evaluated; operational execution assumptions apply."

    sim_m = compute_profitability(sim_tx, sim_costs, profile)
    base_op = float(base_m.operating_profit) if base_m.operating_profit is not None else float(base_m.contribution_margin)
    sim_op = float(sim_m.operating_profit) if sim_m.operating_profit is not None else float(sim_m.contribution_margin)

    return {
        "engine": "Profitability Metrics Engine (Reused)",
        "is_simulated": True,
        "currency": currency,
        "baseline": {
            "net_sales": float(base_m.net_sales),
            "contribution_margin": float(base_m.contribution_margin),
            "operating_profit": base_op,
        },
        "simulated": {
            "net_sales": float(sim_m.net_sales),
            "contribution_margin": float(sim_m.contribution_margin),
            "operating_profit": sim_op,
        },
        "delta_operating_profit": round(sim_op - base_op, 2),
        "assumptions": [assumption_note],
        "uncertainty_note": "Counterfactual model estimate; not a guaranteed realized outcome.",
    }
