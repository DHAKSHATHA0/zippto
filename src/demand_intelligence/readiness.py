"""Data readiness assessment for tenant demand forecasting."""

from typing import Dict, List
import pandas as pd

MIN_FORECAST_HISTORY_DAYS = 14


def assess_demand_readiness(
    tx_df: pd.DataFrame,
    inv_df: pd.DataFrame = None,
    expected_currency: str = "INR",
    expected_timezone: str = "Asia/Kolkata",
) -> Dict:
    """
    Evaluate whether a tenant's datasets have sufficient history and quality
    for reliable demand forecasting. Never forecasts on insufficient history.
    """
    warnings: List[str] = []
    blocking_reasons: List[str] = []

    if tx_df is None or tx_df.empty:
        return {
            "is_ready": False,
            "history_days": 0,
            "missing_dates_count": 0,
            "has_inventory_snapshots": False,
            "duplicate_transactions": 0,
            "returns_or_cancellations": 0,
            "warnings": [],
            "blocking_reasons": ["No sales transactions available for this business."],
        }

    # Timestamp completeness
    ts = pd.to_datetime(tx_df.get("transaction_timestamp"), errors="coerce")
    invalid_ts = int(ts.isna().sum())
    if invalid_ts > 0:
        warnings.append(f"{invalid_ts} transactions have missing/invalid timestamps.")

    valid_dates = ts.dropna().dt.normalize()
    if valid_dates.empty:
        return {
            "is_ready": False,
            "history_days": 0,
            "missing_dates_count": 0,
            "has_inventory_snapshots": False,
            "duplicate_transactions": 0,
            "returns_or_cancellations": 0,
            "warnings": warnings,
            "blocking_reasons": ["No valid transaction timestamps found."],
        }

    min_dt, max_dt = valid_dates.min(), valid_dates.max()
    span_days = int((max_dt - min_dt).days) + 1
    observed_days = int(valid_dates.nunique())
    missing_dates = max(0, span_days - observed_days)
    if missing_dates > 0:
        warnings.append(f"{missing_dates} calendar dates have zero recorded sales within the {span_days}-day span.")

    if observed_days < MIN_FORECAST_HISTORY_DAYS:
        blocking_reasons.append(
            f"Insufficient historical coverage: {observed_days} observed days (minimum {MIN_FORECAST_HISTORY_DAYS} required)."
        )

    # Product & store mappings
    for col in ("store_id", "product_id"):
        if col not in tx_df.columns or tx_df[col].isna().any():
            warnings.append(f"Missing or incomplete '{col}' mappings.")

    # Quantity & price validity
    if "quantity" in tx_df.columns:
        bad_q = int((pd.to_numeric(tx_df["quantity"], errors="coerce").isna()).sum())
        if bad_q > 0:
            warnings.append(f"{bad_q} transactions have invalid quantities.")
    if "gross_amount" in tx_df.columns:
        bad_p = int((pd.to_numeric(tx_df["gross_amount"], errors="coerce") < 0).sum())
        if bad_p > 0:
            warnings.append(f"{bad_p} transactions have negative gross amounts.")

    # Duplicates
    dups = int(tx_df["transaction_id"].duplicated().sum()) if "transaction_id" in tx_df.columns else 0
    if dups > 0:
        warnings.append(f"{dups} duplicate transaction_id rows detected.")

    # Returns / cancellations
    ret_cnt = 0
    if "status" in tx_df.columns:
        ret_cnt = int(tx_df["status"].astype(str).str.upper().isin(["RETURNED", "REFUNDED", "CANCELLED"]).sum())
    if "refund_amount" in tx_df.columns:
        ret_cnt = max(ret_cnt, int((pd.to_numeric(tx_df["refund_amount"], errors="coerce").fillna(0) > 0).sum()))

    # Currency & timezone consistency
    if "currency" in tx_df.columns:
        currs = [str(c) for c in tx_df["currency"].dropna().unique()]
        if len(currs) > 1 or (currs and currs[0] != expected_currency):
            blocking_reasons.append(f"Mixed or unexpected currencies: {currs} (expected {expected_currency}).")
    if "timezone" in tx_df.columns:
        tzs = [str(t) for t in tx_df["timezone"].dropna().unique()]
        if len(tzs) > 1 or (tzs and tzs[0] != expected_timezone):
            warnings.append(f"Inconsistent timezones: {tzs} (expected {expected_timezone}).")

    has_inv = inv_df is not None and not inv_df.empty
    if not has_inv:
        warnings.append("Inventory snapshots unavailable; stockout periods cannot be masked from demand.")

    return {
        "is_ready": len(blocking_reasons) == 0,
        "history_days": observed_days,
        "span_days": span_days,
        "date_range": f"{min_dt.strftime('%Y-%m-%d')} to {max_dt.strftime('%Y-%m-%d')}",
        "missing_dates_count": missing_dates,
        "has_inventory_snapshots": has_inv,
        "duplicate_transactions": dups,
        "returns_or_cancellations": ret_cnt,
        "warnings": warnings,
        "blocking_reasons": blocking_reasons,
    }
