"""Scenario configuration dataclass and presets for NightOps Simulator."""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class ScenarioConfig:
    """Complete configuration for a NightOps simulation scenario."""

    name: str
    description: str = ""
    # Mode: 'historical_56d' (reconciles 1:1 with Phase 4) or 'forecast_28d'
    horizon_mode: str = "historical_56d"

    # Operating strategy
    cities: List[str] = field(default_factory=lambda: ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"])
    operating_hours: List[int] = field(default_factory=lambda: [0, 1, 2, 3])
    stores_per_city: Optional[int] = None  # None = all night-enabled stores (4 per city)
    operating_days_per_week: int = 7  # 1..7
    store_cost_hour_scaling: str = "proportional"  # 'proportional' (hours/4) or 'fixed' (full 2300/night)

    # Commercial strategy
    delivery_fee_mode: str = "baseline_actual"  # 'baseline_actual', 'flat', 'free_all', 'targeted_free'
    flat_delivery_fee_inr: float = 25.0
    free_delivery_target_segment: Optional[str] = None  # 'Hybrid', 'Night-Only', 'Night Repeat', 'Night Occasional'
    mov_threshold_inr: float = 0.0  # 0, 500, 550, 600
    discount_multiplier: float = 1.0

    # Cost & capacity strategy
    rider_cost_per_order_inr: Optional[float] = None  # None = use cost_rider_by_hour.csv (58.0)
    packaging_cost_per_order_inr: float = 7.0
    store_cost_per_store_night_inr: float = 2300.0
    available_riders_per_city_hour: int = 15  # capacity check
    rider_orders_per_hour: float = 2.0  # productivity

    # Demand response assumptions ('conservative', 'base', 'optimistic')
    assumption_case: str = "base"
    custom_fee_elasticity_per_10inr: Optional[float] = None
    custom_mov_order_retention: Optional[float] = None
    custom_mov_aov_uplift_pct: Optional[float] = None
