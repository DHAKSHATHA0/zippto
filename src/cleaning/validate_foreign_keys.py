"""Foreign key and referential integrity validation."""

from typing import Dict
import pandas as pd


def validate_foreign_keys(
    orders: pd.DataFrame,
    customers: pd.DataFrame,
    riders: pd.DataFrame,
    stores: pd.DataFrame,
    experiment: pd.DataFrame,
) -> Dict:
    """
    Validate all foreign key relationships on cleaned non-test orders and dimensions.
    Raises ValueError if any unexpected referential integrity failure is found.
    """
    missing_customers = int((~orders["customer_id"].isin(customers["customer_id"])).sum())
    missing_riders = int((~orders["rider_id"].isin(riders["rider_id"])).sum())
    missing_stores = int((~orders["store_id"].isin(stores["store_id"])).sum())
    exp_missing_cust = int((~experiment["customer_id"].isin(customers["customer_id"])).sum())
    cust_missing_exp = int((~customers["customer_id"].isin(experiment["customer_id"])).sum())

    if missing_customers > 0 or missing_riders > 0 or missing_stores > 0 or exp_missing_cust > 0:
        raise ValueError(
            f"Referential integrity failure: "
            f"missing_customers={missing_customers}, missing_riders={missing_riders}, "
            f"missing_stores={missing_stores}, exp_missing_cust={exp_missing_cust}"
        )

    return {
        "orders_checked": int(len(orders)),
        "missing_customer_fk": missing_customers,
        "missing_rider_fk": missing_riders,
        "missing_store_fk": missing_stores,
        "experiment_missing_customer_fk": exp_missing_cust,
        "customer_missing_experiment_fk": cust_missing_exp,
        "status": "PASSED",
    }
