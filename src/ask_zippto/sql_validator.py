"""Strict read-only SQL validator for Ask Zippto."""

import re
from typing import Tuple

APPROVED_TABLES = {
    "analytical_orders",
    "cleaned_orders",
    "refunds",
    "order_refunds",
    "customers",
    "riders",
    "stores",
    "experiment_assignment",
    "cost_rider_by_hour",
    "v_executive_kpis",
    "v_night_day_comparison",
    "v_city_profitability",
    "v_hourly_profitability",
    "v_store_profitability",
    "v_customer_segments",
    "v_night_repeat_rate",
    "v_experiment_summary",
    "v_weekly_performance",
    "v_refund_analysis",
}

FORBIDDEN_KEYWORDS = {
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "ATTACH",
    "DETACH", "COPY", "EXPORT", "IMPORT", "PRAGMA", "REPLACE", "TRUNCATE",
    "GRANT", "REVOKE", "CALL", "EXECUTE", "VACUUM",
}


def validate_sql(sql: str, default_limit: int = 100) -> Tuple[bool, str, str]:
    """
    Validate that SQL is a single read-only SELECT/WITH query referencing only
    approved tables/views, with a row limit <= 200.
    Returns (is_valid, sanitized_sql_or_empty, error_message).
    """
    if not sql or not sql.strip():
        return False, "", "Empty SQL query."

    cleaned = sql.strip()
    # Reject multiple statements (any semicolon not at the very end)
    if ";" in cleaned[:-1]:
        return False, "", "Multiple SQL statements are not allowed."
    cleaned = cleaned.rstrip(";").strip()

    # Must start with SELECT or WITH
    upper = cleaned.upper()
    if not (upper.startswith("SELECT ") or upper.startswith("WITH ")):
        return False, "", "Only SELECT or WITH ... SELECT queries are permitted."

    # Reject forbidden write/DDL keywords as whole words
    tokens = set(re.findall(r"\b[A-Z_]+\b", upper))
    bad = tokens.intersection(FORBIDDEN_KEYWORDS)
    if bad:
        return False, "", f"Forbidden SQL keyword(s) detected: {sorted(bad)}"

    # Reject file-reading functions
    if "READ_CSV" in upper or "READ_PARQUET" in upper or "READ_JSON" in upper:
        return False, "", "Direct file-reading functions are not permitted; query approved views/tables."

    # Check referenced FROM / JOIN identifiers (excluding CTE names defined in WITH)
    cte_names = set(re.findall(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\s+AS\s*\(", cleaned, flags=re.IGNORECASE))
    cte_names_lower = {c.lower() for c in cte_names}
    refs = re.findall(r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)", cleaned, flags=re.IGNORECASE)
    for ref in refs:
        rl = ref.lower()
        if rl not in APPROVED_TABLES and rl not in cte_names_lower:
            return False, "", f"Unapproved table or view referenced: '{ref}'"

    # Enforce LIMIT <= 200
    limit_match = re.search(r"\bLIMIT\s+(\d+)\s*$", cleaned, flags=re.IGNORECASE)
    if limit_match:
        lim = int(limit_match.group(1))
        if lim > 200:
            cleaned = re.sub(r"\bLIMIT\s+\d+\s*$", "LIMIT 200", cleaned, flags=re.IGNORECASE)
    else:
        cleaned = f"{cleaned} LIMIT {default_limit}"

    return True, cleaned, ""
