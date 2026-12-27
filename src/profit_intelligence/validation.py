"""Financial data validation without silent zero-replacement of missing values."""

from typing import List
import pandas as pd

from src.profit_intelligence.exceptions import DataValidationError
from src.profit_intelligence.schemas import DataQualityReport


def validate_financial_inputs(
    tx_df: pd.DataFrame,
    expected_currency: str = "INR",
    expected_timezone: str = "Asia/Kolkata",
) -> DataQualityReport:
    """
    Validate transactions for missing costs, missing quantities, negative prices,
    invalid discounts, duplicate transactions, invalid refund refs, missing store IDs,
    missing timestamps, mixed currencies, and inconsistent timezones.
    Never silently replaces missing financial values with 0.
    """
    warnings: List[str] = []
    incomplete: set = set()
    counts = {}

    if tx_df.empty:
        return DataQualityReport(is_complete=True, warnings=["No transactions in selected scope."], issue_counts={})

    # 1. Mixed currencies (hard error if multiple currencies present)
    if "currency" in tx_df.columns:
        currencies = [str(c) for c in tx_df["currency"].dropna().unique()]
        if len(currencies) > 1 or (currencies and currencies[0] != expected_currency):
            raise DataValidationError(f"Mixed or unexpected currencies detected: {currencies} (expected {expected_currency}).")

    # 2. Inconsistent timezones
    if "timezone" in tx_df.columns:
        tzs = [str(t) for t in tx_df["timezone"].dropna().unique()]
        if len(tzs) > 1 or (tzs and tzs[0] != expected_timezone):
            warnings.append(f"Inconsistent timezones detected: {tzs} (expected {expected_timezone}).")
            incomplete.add("trends")

    # 3. Missing timestamps & store_id
    if "transaction_timestamp" in tx_df.columns:
        miss_ts = int(pd.to_datetime(tx_df["transaction_timestamp"], errors="coerce").isna().sum())
        if miss_ts > 0:
            counts["missing_timestamps"] = miss_ts
            warnings.append(f"{miss_ts} transactions missing valid timestamps.")
            incomplete.add("trends")

    if "store_id" in tx_df.columns:
        miss_st = int(tx_df["store_id"].isna().sum())
        if miss_st > 0:
            counts["missing_store_id"] = miss_st
            warnings.append(f"{miss_st} transactions missing store_id.")
            incomplete.add("store_profitability")

    # 4. Duplicate transactions
    if "transaction_id" in tx_df.columns:
        dups = int(tx_df["transaction_id"].duplicated().sum())
        if dups > 0:
            counts["duplicate_transactions"] = dups
            warnings.append(f"{dups} duplicate transaction_id records detected.")

    # 5. Missing quantities / unit_cost (DO NOT silently replace with 0)
    if "quantity" in tx_df.columns:
        miss_q = int(pd.to_numeric(tx_df["quantity"], errors="coerce").isna().sum())
        if miss_q > 0:
            counts["missing_quantity"] = miss_q
            warnings.append(f"{miss_q} transactions missing quantity; COGS/unit metrics incomplete.")
            incomplete.update({"cogs", "gross_profit", "operating_profit"})

    if "unit_cost" in tx_df.columns:
        miss_c = int(pd.to_numeric(tx_df["unit_cost"], errors="coerce").isna().sum())
        if miss_c > 0:
            counts["missing_unit_cost"] = miss_c
            warnings.append(f"{miss_c} transactions missing unit_cost; COGS & gross profit marked incomplete.")
            incomplete.update({"cogs", "gross_profit", "operating_profit"})

    # 6. Negative prices / gross_amount
    if "gross_amount" in tx_df.columns:
        neg_p = int((pd.to_numeric(tx_df["gross_amount"], errors="coerce") < 0).sum())
        if neg_p > 0:
            counts["negative_gross_amount"] = neg_p
            warnings.append(f"{neg_p} transactions have negative gross_amount.")

    # 7. Invalid discounts (discount < 0 or discount > gross_amount)
    if "discount_amount" in tx_df.columns and "gross_amount" in tx_df.columns:
        d = pd.to_numeric(tx_df["discount_amount"], errors="coerce")
        g = pd.to_numeric(tx_df["gross_amount"], errors="coerce")
        bad_d = int(((d < 0) | (d > g)).sum())
        if bad_d > 0:
            counts["invalid_discounts"] = bad_d
            warnings.append(f"{bad_d} transactions have invalid discounts (<0 or >gross_amount).")

    # 8. Invalid refund references
    if "refund_amount" in tx_df.columns and "refund_ref_valid" in tx_df.columns:
        bad_ref = int((~tx_df["refund_ref_valid"].astype(bool)).sum())
        if bad_ref > 0:
            counts["invalid_refund_references"] = bad_ref
            warnings.append(f"{bad_ref} refund records have invalid original transaction references.")

    return DataQualityReport(
        is_complete=len(incomplete) == 0,
        warnings=warnings,
        incomplete_metrics=sorted(incomplete),
        issue_counts=counts,
    )
