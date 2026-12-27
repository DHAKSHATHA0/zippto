"""Main NightOps scenario execution engine."""

from typing import Dict, Tuple
import pandas as pd

from src.nightops.break_even import compute_scenario_break_even
from src.nightops.cost_engine import compute_scenario_financials
from src.nightops.demand_response import apply_demand_response
from src.nightops.operating_strategy import apply_operating_strategy
from src.nightops.scenario_config import ScenarioConfig


def prepare_base_night_orders(order_econ_df: pd.DataFrame, cust_features_df: pd.DataFrame) -> pd.DataFrame:
    """Load post-launch night orders enriched with customer segment & night frequency tier."""
    sl_night = order_econ_df[
        order_econ_df["is_since_launch"].astype(bool) & order_econ_df["is_night"].astype(bool)
    ].copy()
    seg_cols = cust_features_df[["customer_id", "segment", "night_frequency_tier"]].rename(
        columns={"segment": "customer_segment"}
    )
    return sl_night.merge(seg_cols, on="customer_id", how="left")


def run_scenario(
    config: ScenarioConfig,
    base_night_orders: pd.DataFrame,
    stores_df: pd.DataFrame,
    gross_margin_rate: float = 0.22,
    forecast_scale_factor: float = 1.0,
) -> Dict:
    """
    Execute a single ScenarioConfig end-to-end and return all financial,
    city, hourly, capacity, break-even, and assumption outputs.
    """
    n_nights = 56 if config.horizon_mode == "historical_56d" else 28
    filtered, store_cal, op_meta = apply_operating_strategy(
        base_night_orders, stores_df, config, n_nights_full=n_nights
    )

    if config.horizon_mode == "forecast_28d":
        # Scale historical 56d sample weights to match 28d Phase 5 forecast volume
        days_ratio = op_meta["days_ratio"] * forecast_scale_factor
    else:
        days_ratio = op_meta["days_ratio"]

    sim_orders, assumptions = apply_demand_response(filtered, config, days_ratio=days_ratio)
    summary, city_df, hourly_df, cap_df = compute_scenario_financials(
        sim_orders, store_cal, op_meta, config, gross_margin_rate=gross_margin_rate
    )
    be = compute_scenario_break_even(summary, op_meta, config.store_cost_per_store_night_inr)
    summary["breakeven_orders_per_store_night"] = be["breakeven_orders_per_store_night"]
    summary["breakeven_gap_per_store_night"] = be["breakeven_gap_orders_per_store_night"]
    summary["is_profitable"] = be["is_profitable"]

    return {
        "summary": summary,
        "city_df": city_df,
        "hourly_df": hourly_df,
        "capacity_df": cap_df,
        "break_even": be,
        "assumptions": assumptions,
    }
