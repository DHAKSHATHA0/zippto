"""Centralized business metric registry for Ask Zippto."""

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class MetricDefinition:
    name: str
    definition: str
    source: str
    sql_calculation: str
    time_period: str
    filters: str
    data_type: str  # 'actual', 'experimental', 'forecasted', 'simulated'


METRIC_REGISTRY: Dict[str, MetricDefinition] = {
    "delivered_orders": MetricDefinition(
        name="Delivered Orders",
        definition="Unique non-test orders with status = DELIVERED.",
        source="analytical_orders",
        sql_calculation="COUNT(*)",
        time_period="16 weeks (2026-08-03 to 2026-11-22 IST) or since launch (2026-09-28+)",
        filters="status = 'DELIVERED', is_test = FALSE",
        data_type="actual",
    ),
    "net_gmv": MetricDefinition(
        name="Net GMV",
        definition="Gross Merchandise Value minus linked refunded GMV.",
        source="analytical_orders",
        sql_calculation="ROUND(SUM(net_gmv), 2)",
        time_period="Since launch (2026-09-28 to 2026-11-22 IST)",
        filters="is_since_launch = TRUE",
        data_type="actual",
    ),
    "aov": MetricDefinition(
        name="Average Order Value (AOV)",
        definition="Mean gross GMV per delivered order.",
        source="analytical_orders",
        sql_calculation="ROUND(AVG(gmv), 2)",
        time_period="Since launch (2026-09-28 to 2026-11-22 IST)",
        filters="is_since_launch = TRUE",
        data_type="actual",
    ),
    "refund_rate": MetricDefinition(
        name="Refund Rate",
        definition="Refunded GMV as a percentage of Gross GMV.",
        source="v_night_day_comparison",
        sql_calculation="ROUND(100.0 * SUM(refunded_gmv_inr) / SUM(gmv), 4)",
        time_period="Since launch (56 days)",
        filters="is_since_launch = TRUE",
        data_type="actual",
    ),
    "night_order_share": MetricDefinition(
        name="Night Order Share",
        definition="Percentage of delivered orders placed between 00:00 and before 04:00 IST.",
        source="v_executive_kpis",
        sql_calculation="ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4)",
        time_period="Since launch (56 days)",
        filters="is_since_launch = TRUE",
        data_type="actual",
    ),
    "on_time_delivery_rate": MetricDefinition(
        name="On-Time Delivery Rate",
        definition="Percentage of delivered orders with delivered_minutes <= promised_minutes.",
        source="v_night_day_comparison",
        sql_calculation="ROUND(100.0 * SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) / COUNT(*), 4)",
        time_period="Since launch (56 days)",
        filters="is_since_launch = TRUE",
        data_type="actual",
    ),
    "contribution_margin": MetricDefinition(
        name="Contribution Margin",
        definition="Net Revenue (22%*(GMV-Discount-Refund) + Delivery Fee) minus Rider, Packaging (INR 7), and Night Store Cost (INR 2,300/store-night).",
        source="v_night_day_comparison / v_city_profitability",
        sql_calculation="contribution_margin_inr",
        time_period="Since launch (56 nights, 896 store-nights)",
        filters="is_since_launch = TRUE",
        data_type="actual",
    ),
    "contribution_margin_per_order": MetricDefinition(
        name="Contribution Margin per Order",
        definition="Total Contribution Margin divided by delivered orders.",
        source="v_night_day_comparison / v_city_profitability",
        sql_calculation="contribution_margin_per_order_inr",
        time_period="Since launch (56 nights)",
        filters="is_since_launch = TRUE",
        data_type="actual",
    ),
    "night_repeat_rate": MetricDefinition(
        name="Night Repeat Rate",
        definition="Share of night-ordering customers (1+ orders) who placed 2+ night orders since launch.",
        source="v_night_repeat_rate",
        sql_calculation="night_repeat_rate_pct",
        time_period="Since launch (56 nights)",
        filters="is_since_launch = TRUE AND is_night = TRUE",
        data_type="actual",
    ),
    "customer_retention": MetricDefinition(
        name="Customer Retention",
        definition="Weekly cohort retention % by segment (Hybrid, Day-Only, Night-Only).",
        source="customer_retention.csv",
        sql_calculation="weighted_retention_pct",
        time_period="Post-launch Weeks 9-16",
        filters="week_offset > 0",
        data_type="actual",
    ),
    "experiment_lift": MetricDefinition(
        name="Experiment Lift (Free Delivery vs Control)",
        definition="Relative % lift in night orders per assigned user (ITT, N=42,000).",
        source="experiment_statistical_results.csv / v_experiment_summary",
        sql_calculation="rel_lift_pct",
        time_period="8-week experiment (2026-09-28 to 2026-11-22)",
        filters="assigned_users = 42,000",
        data_type="experimental",
    ),
    "forecasted_orders": MetricDefinition(
        name="Forecasted Night Orders",
        definition="28-day out-of-sample predicted night order volume using 14d DoW Moving Average.",
        source="daily_forecast.csv / city_forecast.csv",
        sql_calculation="SUM(predicted_night_orders)",
        time_period="Next 4 weeks (2026-11-23 to 2026-12-20)",
        filters="forecast_horizon = 28 days",
        data_type="forecasted",
    ),
    "forecasted_contribution_margin": MetricDefinition(
        name="Forecasted Contribution Margin",
        definition="Predicted 4-week contribution margin connecting demand forecast with Phase 4 unit economics.",
        source="profitability_forecast.csv",
        sql_calculation="expected_contribution_margin_inr",
        time_period="Next 4 weeks (2026-11-23 to 2026-12-20)",
        filters="scenario = Baseline / Alternative",
        data_type="forecasted",
    ),
    "scenario_contribution_margin": MetricDefinition(
        name="Simulated Scenario Contribution Margin",
        definition="Contribution margin computed by NightOps simulator under configured operating/commercial levers.",
        source="src/nightops/scenario_engine.py",
        sql_calculation="summary['contribution_margin_inr']",
        time_period="56-night equivalent (or 28-day forecast)",
        filters="ScenarioConfig",
        data_type="simulated",
    ),
}
