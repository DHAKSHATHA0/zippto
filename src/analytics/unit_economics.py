"""Unit economics SQL query wrappers."""

from typing import Dict
import pandas as pd

from src.analytics.database import get_connection


def get_unit_economics_tables() -> Dict[str, pd.DataFrame]:
    """Fetch city, hourly, store, weekly, and night-vs-day profitability from DuckDB views."""
    con = get_connection(read_only=True)
    try:
        return {
            "night_day": con.execute("SELECT * FROM v_night_day_comparison").fetchdf(),
            "city": con.execute("SELECT * FROM v_city_profitability").fetchdf(),
            "hourly": con.execute("SELECT * FROM v_hourly_profitability").fetchdf(),
            "store": con.execute("SELECT * FROM v_store_profitability").fetchdf(),
            "weekly": con.execute("SELECT * FROM v_weekly_performance").fetchdf(),
            "refunds": con.execute("SELECT * FROM v_refund_analysis").fetchdf(),
        }
    finally:
        con.close()
