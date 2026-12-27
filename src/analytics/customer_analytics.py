"""Customer analytics SQL query wrappers."""

from typing import Dict
import pandas as pd

from src.analytics.database import get_connection


def get_customer_analytics_tables() -> Dict[str, pd.DataFrame]:
    """Fetch customer segments, night repeat rate, and weekly retention from DuckDB."""
    con = get_connection(read_only=True)
    try:
        segments = con.execute("SELECT * FROM v_customer_segments").fetchdf()
        repeat_rate = con.execute("SELECT * FROM v_night_repeat_rate").fetchdf()
        weekly_retention = con.execute("""
            WITH first_night AS (
                SELECT customer_id, MIN(week_number) AS cohort_week
                FROM analytical_orders
                WHERE is_since_launch AND is_night
                GROUP BY customer_id
            ),
            activity AS (
                SELECT
                    f.cohort_week,
                    o.week_number - f.cohort_week AS weeks_since_first_night,
                    COUNT(DISTINCT o.customer_id) AS active_night_customers
                FROM first_night f
                JOIN analytical_orders o
                    ON f.customer_id = o.customer_id AND o.is_since_launch AND o.is_night
                GROUP BY 1, 2
            )
            SELECT
                a.cohort_week,
                a.weeks_since_first_night,
                a.active_night_customers,
                c.cohort_size,
                ROUND(100.0 * a.active_night_customers / c.cohort_size, 2) AS retention_pct
            FROM activity a
            JOIN (
                SELECT cohort_week, COUNT(*) AS cohort_size FROM first_night GROUP BY 1
            ) c USING (cohort_week)
            ORDER BY a.cohort_week, a.weeks_since_first_night
        """).fetchdf()
        return {
            "segments": segments,
            "repeat_rate": repeat_rate,
            "weekly_retention": weekly_retention,
        }
    finally:
        con.close()
