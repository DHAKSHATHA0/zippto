"""Experiment metrics SQL query wrappers."""

from typing import Dict
import pandas as pd

from src.analytics.database import get_connection


def get_experiment_tables() -> Dict[str, pd.DataFrame]:
    """Fetch overall and weekly A/B experiment metrics from DuckDB."""
    con = get_connection(read_only=True)
    try:
        summary = con.execute("SELECT * FROM v_experiment_summary").fetchdf()
        weekly = con.execute("""
            WITH assigned AS (
                SELECT experiment_group, COUNT(*) AS assigned_users
                FROM experiment_assignment
                GROUP BY experiment_group
            ),
            weekly_orders AS (
                SELECT
                    week_number,
                    experiment_group,
                    COUNT(*) AS night_orders,
                    COUNT(DISTINCT customer_id) AS night_users,
                    ROUND(AVG(gmv), 2) AS night_aov_inr
                FROM analytical_orders
                WHERE is_since_launch AND is_night
                GROUP BY week_number, experiment_group
            )
            SELECT
                w.week_number,
                w.experiment_group,
                a.assigned_users,
                w.night_users,
                w.night_orders,
                ROUND(w.night_orders * 1.0 / a.assigned_users, 6) AS night_orders_per_assigned_user,
                w.night_aov_inr
            FROM weekly_orders w
            JOIN assigned a USING (experiment_group)
            ORDER BY w.week_number, w.experiment_group
        """).fetchdf()
        return {"summary": summary, "weekly": weekly}
    finally:
        con.close()
