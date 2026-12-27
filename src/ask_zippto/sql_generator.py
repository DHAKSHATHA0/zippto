"""Provider-independent Text-to-SQL generator with deterministic schema-aware templates."""

import os
from typing import Dict, Optional


def get_llm_provider_status() -> Dict:
    """Detect whether an external LLM API key is configured in environment variables."""
    if os.environ.get("OPENAI_API_KEY"):
        return {"configured": True, "provider": "openai"}
    if os.environ.get("GEMINI_API_KEY"):
        return {"configured": True, "provider": "gemini"}
    if os.environ.get("ANTHROPIC_API_KEY"):
        return {"configured": True, "provider": "anthropic"}
    return {"configured": False, "provider": "deterministic_fallback"}


def generate_sql_for_plan(question: str, plan: Dict) -> str:
    """
    Generate a read-only DuckDB SQL query against approved views/tables
    for the given query plan.
    """
    ql = question.lower()
    action = plan["action"]
    city = plan["params"].get("city")

    if action == "profitability":
        if city:
            return (
                f"SELECT city, day_night, orders, net_gmv_inr, net_revenue_contribution_inr, "
                f"rider_cost_inr, packaging_cost_inr, store_cost_inr, contribution_margin_inr, "
                f"contribution_margin_per_order_inr "
                f"FROM v_city_profitability WHERE city = '{city}' ORDER BY day_night"
            )
        if "hour" in ql:
            return (
                "SELECT order_hour, day_night, orders, aov_inr, net_revenue_contribution_inr, "
                "rider_cost_inr, allocated_store_cost_inr, contribution_margin_inr, "
                "contribution_margin_per_order_inr "
                "FROM v_hourly_profitability ORDER BY contribution_margin_per_order_inr DESC"
            )
        if "city" in ql or "losing the most" in ql or "worst" in ql or "cities" in ql:
            return (
                "SELECT city, orders, net_gmv_inr, net_revenue_contribution_inr, "
                "rider_cost_inr, store_cost_inr, contribution_margin_inr, contribution_margin_per_order_inr "
                "FROM v_city_profitability WHERE day_night = 'Night' "
                "ORDER BY contribution_margin_per_order_inr ASC"
            )
        return (
            "SELECT day_night, orders, net_gmv_inr, net_revenue_contribution_inr, "
            "rider_cost_inr, packaging_cost_inr, store_cost_inr, contribution_margin_inr, "
            "contribution_margin_per_order_inr FROM v_night_day_comparison ORDER BY day_night"
        )

    if action == "experiment":
        return (
            "SELECT experiment_group, assigned_users, night_ordering_users, night_penetration_pct, "
            "night_orders, night_orders_per_assigned_user, night_aov_inr, "
            "night_cm_before_store_per_assigned_user FROM v_experiment_summary ORDER BY experiment_group"
        )

    if action == "customer":
        if "repeat" in ql and "segment" not in ql:
            return "SELECT * FROM v_night_repeat_rate"
        return (
            "SELECT segment, customers, avg_total_orders, avg_night_orders, avg_day_orders, "
            "avg_net_gmv_inr, total_net_gmv_inr FROM v_customer_segments ORDER BY customers DESC"
        )

    # descriptive_sql
    if "refund" in ql:
        return "SELECT day_night, orders, gross_gmv_inr, refunded_gmv_inr, refund_rate_pct FROM v_night_day_comparison ORDER BY day_night"
    if "on-time" in ql or "on time" in ql:
        return "SELECT day_night, orders, on_time_pct FROM v_night_day_comparison ORDER BY day_night"
    if "aov" in ql:
        return "SELECT day_night, orders, aov_inr FROM v_night_day_comparison ORDER BY day_night"
    if "gmv" in ql and "city" in ql:
        return "SELECT city, SUM(orders) AS orders, ROUND(SUM(net_gmv_inr), 2) AS net_gmv_inr FROM v_city_profitability GROUP BY city ORDER BY net_gmv_inr DESC"
    return "SELECT * FROM v_executive_kpis"
