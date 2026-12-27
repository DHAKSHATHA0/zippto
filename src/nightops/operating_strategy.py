"""Operating strategy: city, hour, store count, and operating-night calendar builder."""

from typing import Dict, Tuple
import pandas as pd

from src.nightops.scenario_config import ScenarioConfig


def apply_operating_strategy(
    base_orders: pd.DataFrame,
    stores_df: pd.DataFrame,
    config: ScenarioConfig,
    n_nights_full: int = 56,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict]:
    """
    Filter base night orders and build the operating store-night calendar
    according to cities, operating hours, participating stores, and operating days.
    Closed stores and excluded cities incur zero fixed cost.
    """
    night_stores = stores_df[stores_df["night_enabled"].astype(bool)].copy()
    night_stores = night_stores[night_stores["city"].isin(config.cities)].sort_values(["city", "store_id"])

    if config.stores_per_city is not None:
        night_stores = (
            night_stores.groupby("city", group_keys=False)
            .head(int(config.stores_per_city))
            .reset_index(drop=True)
        )

    active_store_ids = set(night_stores["store_id"].tolist())
    active_hours = set(config.operating_hours)
    days_ratio = max(1, min(7, int(config.operating_days_per_week))) / 7.0

    # Filter orders
    filtered = base_orders[
        base_orders["city"].isin(config.cities)
        & base_orders["order_hour"].isin(active_hours)
        & base_orders["store_id"].isin(active_store_ids)
    ].copy()

    # Store cost per operating night
    if config.store_cost_hour_scaling == "proportional":
        hour_cost_factor = len(active_hours) / 4.0
    else:
        hour_cost_factor = 1.0

    effective_nights = n_nights_full * days_ratio
    per_store_night_cost = float(config.store_cost_per_store_night_inr) * hour_cost_factor

    # Build store-night calendar (per store x active_nights)
    cal_rows = []
    for _, s in night_stores.iterrows():
        s_orders = int((filtered["store_id"] == s["store_id"]).sum())
        cal_rows.append({
            "store_id": s["store_id"],
            "city": s["city"],
            "operating_nights": round(effective_nights, 2),
            "cost_per_store_night_inr": round(per_store_night_cost, 2),
            "total_store_cost_inr": round(effective_nights * per_store_night_cost, 2),
            "orders": round(s_orders * days_ratio, 2),
        })
    store_cal = pd.DataFrame(cal_rows)

    meta = {
        "active_cities": sorted(night_stores["city"].unique().tolist()),
        "active_stores": int(len(night_stores)),
        "active_hours": sorted(active_hours),
        "days_ratio": days_ratio,
        "hour_cost_factor": hour_cost_factor,
        "total_store_nights": round(float(len(night_stores) * effective_nights), 2),
        "total_fixed_store_cost_inr": round(float(store_cal["total_store_cost_inr"].sum()), 2) if not store_cal.empty else 0.0,
    }
    return filtered, store_cal, meta
