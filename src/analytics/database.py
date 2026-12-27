"""DuckDB connection manager and reusable analytical views."""

import json
from pathlib import Path
import duckdb

from config.settings import PROCESSED_DIR, RAW_FILES

DB_PATH = PROCESSED_DIR / "zippto_analytics.duckdb"


def get_connection(read_only: bool = True) -> duckdb.DuckDBPyConnection:
    """Return a DuckDB connection to zippto_analytics.duckdb."""
    return duckdb.connect(str(DB_PATH), read_only=read_only)


def load_cost_params() -> dict:
    """Load verified cost parameters from data/cost_sheet.json."""
    with open(RAW_FILES["cost_sheet"], "r", encoding="utf-8") as f:
        return json.load(f)


def create_analytical_views() -> None:
    """Create or replace all 10 reusable analytical views in DuckDB."""
    costs = load_cost_params()
    gm = float(costs["gross_margin_on_goods"])
    pkg = float(costs["packaging_cost_per_order"])
    store_night_cost = float(costs["night_store_cost_per_store_per_night_inr"])

    con = get_connection(read_only=False)
    try:
        # 1. v_executive_kpis (since launch + all 16 weeks)
        con.execute(f"""
        CREATE OR REPLACE VIEW v_executive_kpis AS
        WITH store_nights AS (
            SELECT COUNT(*) * {store_night_cost} AS total_night_store_cost
            FROM stores s
            CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL '1 day') AS t(dt)
            WHERE s.night_enabled
        )
        SELECT
            (SELECT COUNT(*) FROM analytical_orders) AS total_delivered_orders_16w,
            COUNT(*) AS orders_since_launch,
            SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders_since_launch,
            ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_share_pct,
            ROUND(SUM(gmv), 2) AS gross_gmv_since_launch_inr,
            ROUND(SUM(refunded_gmv_inr), 2) AS refunded_gmv_since_launch_inr,
            ROUND(SUM(net_gmv), 2) AS net_gmv_since_launch_inr,
            ROUND(AVG(gmv), 2) AS aov_since_launch_inr,
            ROUND(100.0 * SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) / COUNT(*), 4) AS on_time_pct_since_launch,
            ROUND(
                SUM({gm} * (gmv - discount - refunded_gmv_inr) + delivery_fee - rider_cost_per_order - {pkg})
                - (SELECT total_night_store_cost FROM store_nights),
                2
            ) AS total_contribution_margin_since_launch_inr
        FROM analytical_orders
        WHERE is_since_launch;
        """)

        # 2. v_night_day_comparison (since launch)
        con.execute(f"""
        CREATE OR REPLACE VIEW v_night_day_comparison AS
        WITH store_nights AS (
            SELECT COUNT(*) * {store_night_cost} AS total_night_store_cost
            FROM stores s
            CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL '1 day') AS t(dt)
            WHERE s.night_enabled
        )
        SELECT
            o.day_night,
            COUNT(*) AS orders,
            ROUND(SUM(o.gmv), 2) AS gross_gmv_inr,
            ROUND(SUM(o.discount), 2) AS discount_inr,
            ROUND(SUM(o.refunded_gmv_inr), 2) AS refunded_gmv_inr,
            ROUND(SUM(o.net_gmv), 2) AS net_gmv_inr,
            ROUND(AVG(o.gmv), 2) AS aov_inr,
            ROUND(100.0 * SUM(CASE WHEN o.is_on_time THEN 1 ELSE 0 END) / COUNT(*), 4) AS on_time_pct,
            ROUND(100.0 * SUM(o.refunded_gmv_inr) / SUM(o.gmv), 4) AS refund_rate_pct,
            ROUND(SUM({gm} * (o.gmv - o.discount)), 2) AS goods_gross_profit_inr,
            ROUND(SUM(o.delivery_fee), 2) AS delivery_fee_inr,
            ROUND(SUM({gm} * o.refunded_gmv_inr), 2) AS refund_margin_impact_inr,
            ROUND(SUM({gm} * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee), 2) AS net_revenue_contribution_inr,
            ROUND(SUM(o.rider_cost_per_order), 2) AS rider_cost_inr,
            ROUND(SUM({pkg}), 2) AS packaging_cost_inr,
            CASE WHEN o.day_night = 'Night' THEN ROUND(sn.total_night_store_cost, 2) ELSE 0.0 END AS store_cost_inr,
            ROUND(
                SUM({gm} * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee)
                - SUM(o.rider_cost_per_order) - SUM({pkg})
                - CASE WHEN o.day_night = 'Night' THEN sn.total_night_store_cost ELSE 0.0 END,
                2
            ) AS contribution_margin_inr,
            ROUND(
                (SUM({gm} * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee)
                - SUM(o.rider_cost_per_order) - SUM({pkg})
                - CASE WHEN o.day_night = 'Night' THEN sn.total_night_store_cost ELSE 0.0 END) / COUNT(*),
                2
            ) AS contribution_margin_per_order_inr
        FROM analytical_orders o
        CROSS JOIN store_nights sn
        WHERE o.is_since_launch
        GROUP BY o.day_night, sn.total_night_store_cost
        ORDER BY o.day_night;
        """)

        # 3. v_city_profitability (since launch, by city & day_night)
        con.execute(f"""
        CREATE OR REPLACE VIEW v_city_profitability AS
        WITH city_store_nights AS (
            SELECT s.city, COUNT(*) * {store_night_cost} AS night_store_cost_inr
            FROM stores s
            CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL '1 day') AS t(dt)
            WHERE s.night_enabled
            GROUP BY s.city
        )
        SELECT
            o.city,
            o.day_night,
            COUNT(*) AS orders,
            ROUND(SUM(o.gmv), 2) AS gross_gmv_inr,
            ROUND(SUM(o.discount), 2) AS discount_inr,
            ROUND(SUM(o.refunded_gmv_inr), 2) AS refunded_gmv_inr,
            ROUND(SUM(o.net_gmv), 2) AS net_gmv_inr,
            ROUND(AVG(o.gmv), 2) AS aov_inr,
            ROUND(100.0 * SUM(CASE WHEN o.is_on_time THEN 1 ELSE 0 END) / COUNT(*), 2) AS on_time_pct,
            ROUND(SUM({gm} * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee), 2) AS net_revenue_contribution_inr,
            ROUND(SUM(o.rider_cost_per_order), 2) AS rider_cost_inr,
            ROUND(SUM({pkg}), 2) AS packaging_cost_inr,
            CASE WHEN o.day_night = 'Night' THEN ROUND(csn.night_store_cost_inr, 2) ELSE 0.0 END AS store_cost_inr,
            ROUND(
                SUM({gm} * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee)
                - SUM(o.rider_cost_per_order) - SUM({pkg})
                - CASE WHEN o.day_night = 'Night' THEN csn.night_store_cost_inr ELSE 0.0 END,
                2
            ) AS contribution_margin_inr,
            ROUND(
                (SUM({gm} * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee)
                - SUM(o.rider_cost_per_order) - SUM({pkg})
                - CASE WHEN o.day_night = 'Night' THEN csn.night_store_cost_inr ELSE 0.0 END) / COUNT(*),
                2
            ) AS contribution_margin_per_order_inr
        FROM analytical_orders o
        JOIN city_store_nights csn USING (city)
        WHERE o.is_since_launch
        GROUP BY o.city, o.day_night, csn.night_store_cost_inr
        ORDER BY o.city, o.day_night;
        """)

        # 4. v_hourly_profitability (since launch, store cost allocated evenly across 4 night hours 0-3)
        con.execute(f"""
        CREATE OR REPLACE VIEW v_hourly_profitability AS
        WITH total_night_store AS (
            SELECT COUNT(*) * {store_night_cost} AS total_cost
            FROM stores s
            CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL '1 day') AS t(dt)
            WHERE s.night_enabled
        )
        SELECT
            o.order_hour,
            o.day_night,
            COUNT(*) AS orders,
            ROUND(SUM(o.net_gmv), 2) AS net_gmv_inr,
            ROUND(AVG(o.gmv), 2) AS aov_inr,
            ROUND(SUM({gm} * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee), 2) AS net_revenue_contribution_inr,
            ROUND(SUM(o.rider_cost_per_order), 2) AS rider_cost_inr,
            ROUND(SUM({pkg}), 2) AS packaging_cost_inr,
            CASE WHEN o.order_hour < 4 THEN ROUND((SELECT total_cost FROM total_night_store) / 4.0, 2) ELSE 0.0 END AS allocated_store_cost_inr,
            ROUND(
                SUM({gm} * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee)
                - SUM(o.rider_cost_per_order) - SUM({pkg})
                - CASE WHEN o.order_hour < 4 THEN (SELECT total_cost FROM total_night_store) / 4.0 ELSE 0.0 END,
                2
            ) AS contribution_margin_inr,
            ROUND(
                (SUM({gm} * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee)
                - SUM(o.rider_cost_per_order) - SUM({pkg})
                - CASE WHEN o.order_hour < 4 THEN (SELECT total_cost FROM total_night_store) / 4.0 ELSE 0.0 END) / COUNT(*),
                2
            ) AS contribution_margin_per_order_inr
        FROM analytical_orders o
        WHERE o.is_since_launch
        GROUP BY o.order_hour, o.day_night
        ORDER BY o.order_hour;
        """)

        # 5. v_store_profitability (since launch, Night vs Day per store)
        con.execute(f"""
        CREATE OR REPLACE VIEW v_store_profitability AS
        WITH store_nights AS (
            SELECT store_id, COUNT(*) * {store_night_cost} AS night_store_cost_inr
            FROM stores s
            CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL '1 day') AS t(dt)
            WHERE s.night_enabled
            GROUP BY store_id
        )
        SELECT
            o.store_id,
            o.city,
            o.night_enabled,
            o.day_night,
            COUNT(*) AS orders,
            ROUND(SUM(o.net_gmv), 2) AS net_gmv_inr,
            ROUND(SUM({gm} * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee), 2) AS net_revenue_contribution_inr,
            ROUND(SUM(o.rider_cost_per_order), 2) AS rider_cost_inr,
            ROUND(SUM({pkg}), 2) AS packaging_cost_inr,
            CASE WHEN o.day_night = 'Night' THEN ROUND(COALESCE(sn.night_store_cost_inr, 0.0), 2) ELSE 0.0 END AS store_cost_inr,
            ROUND(
                SUM({gm} * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee)
                - SUM(o.rider_cost_per_order) - SUM({pkg})
                - CASE WHEN o.day_night = 'Night' THEN COALESCE(sn.night_store_cost_inr, 0.0) ELSE 0.0 END,
                2
            ) AS contribution_margin_inr,
            ROUND(
                (SUM({gm} * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee)
                - SUM(o.rider_cost_per_order) - SUM({pkg})
                - CASE WHEN o.day_night = 'Night' THEN COALESCE(sn.night_store_cost_inr, 0.0) ELSE 0.0 END) / COUNT(*),
                2
            ) AS contribution_margin_per_order_inr
        FROM analytical_orders o
        LEFT JOIN store_nights sn USING (store_id)
        WHERE o.is_since_launch
        GROUP BY o.store_id, o.city, o.night_enabled, o.day_night, sn.night_store_cost_inr
        ORDER BY o.city, o.store_id, o.day_night;
        """)

        # 6. v_customer_segments
        con.execute("""
        CREATE OR REPLACE VIEW v_customer_segments AS
        WITH cust_orders AS (
            SELECT
                customer_id,
                SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
                SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS day_orders,
                COUNT(*) AS total_orders,
                SUM(net_gmv) AS total_net_gmv
            FROM analytical_orders
            WHERE is_since_launch
            GROUP BY customer_id
        ),
        segmented AS (
            SELECT
                customer_id,
                night_orders,
                day_orders,
                total_orders,
                total_net_gmv,
                CASE
                    WHEN night_orders > 0 AND day_orders > 0 THEN 'Hybrid'
                    WHEN night_orders > 0 AND day_orders = 0 THEN 'Night-Only'
                    ELSE 'Day-Only'
                END AS segment
            FROM cust_orders
        )
        SELECT
            segment,
            COUNT(*) AS customers,
            ROUND(AVG(total_orders), 4) AS avg_total_orders,
            ROUND(AVG(night_orders), 4) AS avg_night_orders,
            ROUND(AVG(day_orders), 4) AS avg_day_orders,
            ROUND(AVG(total_net_gmv), 2) AS avg_net_gmv_inr,
            ROUND(SUM(total_net_gmv), 2) AS total_net_gmv_inr
        FROM segmented
        GROUP BY segment
        ORDER BY customers DESC;
        """)

        # 7. v_night_repeat_rate
        con.execute("""
        CREATE OR REPLACE VIEW v_night_repeat_rate AS
        WITH cust_night AS (
            SELECT customer_id, COUNT(*) AS night_orders
            FROM analytical_orders
            WHERE is_since_launch AND is_night
            GROUP BY customer_id
        )
        SELECT
            COUNT(*) AS night_customers_1plus,
            SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers_2plus,
            SUM(CASE WHEN night_orders = 1 THEN 1 ELSE 0 END) AS one_time_night_customers,
            ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
        FROM cust_night;
        """)

        # 8. v_experiment_summary
        con.execute(f"""
        CREATE OR REPLACE VIEW v_experiment_summary AS
        WITH assigned AS (
            SELECT experiment_group, COUNT(*) AS assigned_users
            FROM experiment_assignment
            GROUP BY experiment_group
        ),
        night_perf AS (
            SELECT
                experiment_group,
                COUNT(*) AS night_orders,
                COUNT(DISTINCT customer_id) AS night_ordering_users,
                SUM(gmv) AS night_gross_gmv,
                SUM(net_gmv) AS night_net_gmv,
                SUM({gm} * (gmv - discount - refunded_gmv_inr) + delivery_fee - rider_cost_per_order - {pkg}) AS night_cm_before_store
            FROM analytical_orders
            WHERE is_since_launch AND is_night
            GROUP BY experiment_group
        )
        SELECT
            a.experiment_group,
            a.assigned_users,
            n.night_ordering_users,
            ROUND(100.0 * n.night_ordering_users / a.assigned_users, 4) AS night_penetration_pct,
            n.night_orders,
            ROUND(n.night_orders * 1.0 / a.assigned_users, 6) AS night_orders_per_assigned_user,
            ROUND(n.night_gross_gmv / n.night_orders, 2) AS night_aov_inr,
            ROUND(n.night_cm_before_store / a.assigned_users, 2) AS night_cm_before_store_per_assigned_user
        FROM assigned a
        JOIN night_perf n USING (experiment_group)
        ORDER BY a.experiment_group;
        """)

        # 9. v_weekly_performance
        con.execute(f"""
        CREATE OR REPLACE VIEW v_weekly_performance AS
        WITH weekly_store_nights AS (
            SELECT
                (((CAST(dt AS DATE) - DATE '2026-08-03') // 7) + 1) AS week_number,
                COUNT(*) * {store_night_cost} AS night_store_cost_inr
            FROM stores s
            CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL '1 day') AS t(dt)
            WHERE s.night_enabled
            GROUP BY 1
        )
        SELECT
            o.week_number,
            o.day_night,
            COUNT(*) AS orders,
            COUNT(DISTINCT o.customer_id) AS active_customers,
            ROUND(SUM(o.net_gmv), 2) AS net_gmv_inr,
            ROUND(AVG(o.gmv), 2) AS aov_inr,
            ROUND(100.0 * SUM(CASE WHEN o.is_on_time THEN 1 ELSE 0 END) / COUNT(*), 2) AS on_time_pct,
            ROUND(
                SUM({gm} * (o.gmv - o.discount - o.refunded_gmv_inr) + o.delivery_fee - o.rider_cost_per_order - {pkg})
                - CASE WHEN o.day_night = 'Night' THEN COALESCE(wsn.night_store_cost_inr, 0.0) ELSE 0.0 END,
                2
            ) AS contribution_margin_inr
        FROM analytical_orders o
        LEFT JOIN weekly_store_nights wsn ON o.week_number = wsn.week_number
        GROUP BY o.week_number, o.day_night, wsn.night_store_cost_inr
        ORDER BY o.week_number, o.day_night;
        """)

        # 10. v_refund_analysis
        con.execute("""
        CREATE OR REPLACE VIEW v_refund_analysis AS
        SELECT
            city,
            day_night,
            COUNT(*) AS orders,
            SUM(CASE WHEN has_refund THEN 1 ELSE 0 END) AS refunded_orders,
            ROUND(100.0 * SUM(CASE WHEN has_refund THEN 1 ELSE 0 END) / COUNT(*), 4) AS refunded_order_pct,
            ROUND(SUM(gmv), 2) AS gross_gmv_inr,
            ROUND(SUM(refunded_gmv_inr), 2) AS refunded_gmv_inr,
            ROUND(100.0 * SUM(refunded_gmv_inr) / SUM(gmv), 4) AS refund_rate_pct
        FROM analytical_orders
        WHERE is_since_launch
        GROUP BY city, day_night
        ORDER BY city, day_night;
        """)
    finally:
        con.close()
