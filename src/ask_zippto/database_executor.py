"""Read-only DuckDB query executor for Ask Zippto."""

from typing import Dict
import pandas as pd

from src.analytics.database import get_connection
from src.ask_zippto.sql_validator import validate_sql


def execute_safe_sql(sql: str) -> Dict:
    """Validate and execute a read-only SQL query against zippto_analytics.duckdb."""
    is_valid, safe_sql, err = validate_sql(sql)
    if not is_valid:
        return {"ok": False, "error": err, "sql": sql, "data": pd.DataFrame()}

    con = get_connection(read_only=True)
    try:
        df = con.execute(safe_sql).fetchdf()
        return {"ok": True, "error": "", "sql": safe_sql, "data": df}
    except Exception as exc:
        return {"ok": False, "error": str(exc), "sql": safe_sql, "data": pd.DataFrame()}
    finally:
        con.close()
