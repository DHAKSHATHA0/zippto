"""Evidence-tiered demand and AOV response engine."""

from typing import Dict, List, Tuple
import pandas as pd

from src.nightops.scenario_config import ScenarioConfig

# Observed Phase 4 experiment lift: Free Delivery (INR 0) vs Control (INR 25)
EXP_FREE_DELIVERY_LIFT = 0.14855  # +14.855% on assigned users

# Scenario assumption presets when causal evidence is unavailable
FEE_ELASTICITY_PRESETS = {
    "conservative": -0.06,  # -6% demand per +INR 10 above INR 25
    "base": -0.04,          # -4% demand per +INR 10 above INR 25
    "optimistic": -0.02,    # -2% demand per +INR 10 above INR 25
}

MOV_RETENTION_PRESETS = {
    # (order_retention_rate, aov_uplift_pct)
    500.0: {"conservative": (0.60, 0.18), "base": (0.72, 0.22), "optimistic": (0.85, 0.28)},
    550.0: {"conservative": (0.52, 0.22), "base": (0.65, 0.27), "optimistic": (0.78, 0.34)},
    600.0: {"conservative": (0.45, 0.26), "base": (0.58, 0.32), "optimistic": (0.72, 0.40)},
}


def apply_demand_response(
    filtered_orders: pd.DataFrame,
    config: ScenarioConfig,
    days_ratio: float = 1.0,
) -> Tuple[pd.DataFrame, List[Dict]]:
    """
    Apply commercial strategy (delivery fee, targeted free delivery, MOV) to filtered orders.
    Returns order-level adjusted DataFrame (with `order_weight`, `sim_gmv`, `sim_fee`, `sim_discount`)
    and a full provenance log of every demand adjustment.
    """
    df = filtered_orders.copy()
    df["order_weight"] = float(days_ratio)
    df["sim_gmv"] = df["gmv"].astype(float)
    df["sim_discount"] = (df["discount"].astype(float) * float(config.discount_multiplier))
    df["sim_fee"] = df["delivery_fee_contribution"].astype(float)
    df["sim_refund"] = df["refunded_gmv_inr"].astype(float)

    assumptions_log: List[Dict] = []
    orig_orders = float(df["order_weight"].sum())

    # 1. Delivery Fee Policy
    if config.delivery_fee_mode == "baseline_actual":
        assumptions_log.append({
            "scenario": config.name,
            "lever": "Delivery Fee",
            "original_orders": round(orig_orders, 1),
            "adjustment_factor": 1.0,
            "source": "Actual historical 50/50 split (free_delivery=0, control=25)",
            "evidence_type": "Actual Observed",
            "case": config.assumption_case,
        })
    elif config.delivery_fee_mode == "free_all":
        # Only control arm (~46.3% of orders) moves from INR 25 -> INR 0; avoid double-counting treatment arm!
        ctrl_mask = df["experiment_group"] == "control"
        df.loc[ctrl_mask, "order_weight"] *= (1.0 + EXP_FREE_DELIVERY_LIFT)
        df["sim_fee"] = 0.0
        assumptions_log.append({
            "scenario": config.name,
            "lever": "Delivery Fee (Free All)",
            "original_orders": round(orig_orders, 1),
            "adjustment_factor": round(float(df["order_weight"].sum()) / max(1.0, orig_orders), 4),
            "source": f"Phase 4 RCT lift (+{EXP_FREE_DELIVERY_LIFT*100:.2f}%) applied to control arm only",
            "evidence_type": "Experimentally Estimated",
            "case": config.assumption_case,
        })
    elif config.delivery_fee_mode == "targeted_free":
        target = config.free_delivery_target_segment
        is_target = _segment_mask(df, target)
        # Target users currently in control get free delivery (+14.855% lift); non-target users in treatment pay flat fee
        t_ctrl = is_target & (df["experiment_group"] == "control")
        nt_treat = (~is_target) & (df["experiment_group"] == "free_delivery")
        df.loc[t_ctrl, "order_weight"] *= (1.0 + EXP_FREE_DELIVERY_LIFT)
        df.loc[nt_treat, "order_weight"] *= (1.0 / (1.0 + EXP_FREE_DELIVERY_LIFT))
        df["sim_fee"] = float(config.flat_delivery_fee_inr)
        df.loc[is_target, "sim_fee"] = 0.0
        assumptions_log.append({
            "scenario": config.name,
            "lever": f"Targeted Free Delivery ({target})",
            "original_orders": round(orig_orders, 1),
            "adjustment_factor": round(float(df["order_weight"].sum()) / max(1.0, orig_orders), 4),
            "source": f"Phase 4 RCT lift (+{EXP_FREE_DELIVERY_LIFT*100:.2f}%) applied to {target}; others pay INR {config.flat_delivery_fee_inr}",
            "evidence_type": "Experimentally Estimated",
            "case": config.assumption_case,
        })
    elif config.delivery_fee_mode == "flat":
        # Treatment arm moves from INR 0 -> INR 25 using inverse RCT lift; above INR 25 uses scenario elasticity
        treat_mask = df["experiment_group"] == "free_delivery"
        df.loc[treat_mask, "order_weight"] *= (1.0 / (1.0 + EXP_FREE_DELIVERY_LIFT))
        fee = float(config.flat_delivery_fee_inr)
        if fee > 25.0:
            elast = config.custom_fee_elasticity_per_10inr
            if elast is None:
                elast = FEE_ELASTICITY_PRESETS.get(config.assumption_case, -0.04)
            extra_mult = max(0.1, 1.0 + elast * ((fee - 25.0) / 10.0))
            df["order_weight"] *= extra_mult
            ev_type = "Experimental (0->25) + Scenario Assumption (>25)"
        else:
            ev_type = "Experimentally Estimated (0->25)"
        df["sim_fee"] = fee
        assumptions_log.append({
            "scenario": config.name,
            "lever": f"Flat Delivery Fee INR {fee:.0f}",
            "original_orders": round(orig_orders, 1),
            "adjustment_factor": round(float(df["order_weight"].sum()) / max(1.0, orig_orders), 4),
            "source": f"RCT inverse lift on free_delivery arm; fee>25 elasticity={config.assumption_case}",
            "evidence_type": ev_type,
            "case": config.assumption_case,
        })

    # 2. Minimum Order Value (MOV) Policy
    if config.mov_threshold_inr > 0:
        pre_mov_orders = float(df["order_weight"].sum())
        mov = float(config.mov_threshold_inr)
        preset = MOV_RETENTION_PRESETS.get(mov, MOV_RETENTION_PRESETS[550.0]).get(config.assumption_case, (0.65, 0.25))
        ret = config.custom_mov_order_retention if config.custom_mov_order_retention is not None else preset[0]
        aov_up = config.custom_mov_aov_uplift_pct if config.custom_mov_aov_uplift_pct is not None else preset[1]

        df["order_weight"] *= float(ret)
        df["sim_gmv"] = df["sim_gmv"] * (1.0 + float(aov_up))
        df["sim_refund"] = df["sim_refund"] * (1.0 + float(aov_up))
        assumptions_log.append({
            "scenario": config.name,
            "lever": f"MOV Threshold INR {mov:.0f}",
            "original_orders": round(pre_mov_orders, 1),
            "adjustment_factor": round(float(ret), 4),
            "source": f"Assumed order retention={ret*100:.0f}%, AOV uplift=+{aov_up*100:.0f}% (no causal MOV data)",
            "evidence_type": "Scenario Assumption",
            "case": config.assumption_case,
        })

    return df, assumptions_log


def _segment_mask(df: pd.DataFrame, target: str) -> pd.Series:
    if target == "Hybrid":
        return df["customer_segment"] == "Hybrid"
    if target == "Night-Only":
        return df["customer_segment"] == "Night-Only"
    if target == "Night Repeat":
        return df["night_frequency_tier"] == "Night Repeat"
    if target == "Night Occasional":
        return df["night_frequency_tier"] == "Night Occasional"
    return pd.Series(False, index=df.index)
