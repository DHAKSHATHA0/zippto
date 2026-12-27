"""Phase 1: Dataset inspection, profiling, and data dictionary generation."""

import json
import sys
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import PROCESSED_DIR, RAW_FILES, REPORTS_DIR


def profile_dataframe(name: str, df: pd.DataFrame) -> dict:
    """Compute detailed profile statistics for a DataFrame."""
    profile = {
        "dataset": name,
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "exact_duplicate_rows": int(df.duplicated().sum()),
        "columns": [],
    }
    for col in df.columns:
        s = df[col]
        null_count = int(s.isna().sum())
        nunique = int(s.nunique(dropna=True))
        sample_vals = [str(v) for v in s.dropna().head(3).tolist()]
        col_info = {
            "name": col,
            "dtype": str(s.dtype),
            "null_count": null_count,
            "null_pct": round(null_count / len(df) * 100, 4) if len(df) else 0.0,
            "nunique": nunique,
            "sample_values": sample_vals,
        }
        if pd.api.types.is_numeric_dtype(s) and s.dtype != bool:
            col_info["min"] = float(s.min()) if not s.dropna().empty else None
            col_info["max"] = float(s.max()) if not s.dropna().empty else None
            col_info["mean"] = round(float(s.mean()), 4) if not s.dropna().empty else None
        profile["columns"].append(col_info)
    return profile


def inspect_orders_anomalies(orders: pd.DataFrame, customers: pd.DataFrame, stores: pd.DataFrame, riders: pd.DataFrame) -> dict:
    """Deep-dive into orders.csv data quality issues and referential integrity."""
    anomalies = {}

    # 1. Duplicate order_ids
    dup_id_mask = orders.duplicated(subset=["order_id"], keep=False)
    dup_orders = orders[dup_id_mask].copy()
    anomalies["duplicate_order_id_rows"] = int(dup_id_mask.sum())
    anomalies["unique_order_ids_with_duplicates"] = int(dup_orders["order_id"].nunique())
    anomalies["extra_duplicate_order_id_rows"] = int(orders.duplicated(subset=["order_id"]).sum())

    # Compare attributes across duplicate order_ids
    if not dup_orders.empty:
        compare_cols = ["customer_id", "store_id", "rider_id", "status", "gmv", "discount", "delivery_fee", "is_test"]
        grouped = dup_orders.groupby("order_id")[compare_cols].nunique(dropna=False)
        mismatched = grouped[(grouped > 1).any(axis=1)]
        anomalies["duplicate_order_ids_with_attribute_mismatch"] = int(len(mismatched))
        anomalies["duplicate_source_systems"] = dup_orders["source_system"].value_counts(dropna=False).to_dict()
        # Check if duplicates are same source_system or cross source_system
        ss_per_id = dup_orders.groupby("order_id")["source_system"].nunique()
        anomalies["duplicate_ids_cross_source_system"] = int((ss_per_id > 1).sum())
        anomalies["duplicate_ids_same_source_system"] = int((ss_per_id == 1).sum())

    # 2. City variations
    anomalies["orders_city_values"] = orders["city"].value_counts(dropna=False).to_dict()
    anomalies["customers_city_values"] = customers["city"].value_counts(dropna=False).to_dict()
    anomalies["stores_city_values"] = stores["city"].value_counts(dropna=False).to_dict()
    anomalies["riders_city_values"] = riders["city"].value_counts(dropna=False).to_dict()

    # 3. Source systems & timestamps
    anomalies["source_system_counts"] = orders["source_system"].value_counts(dropna=False).to_dict()
    utc_z_mask = orders["created_at"].astype(str).str.endswith("Z")
    utc_offset_mask = orders["created_at"].astype(str).str.contains(r"\+00:00", regex=True)
    anomalies["created_at_ends_with_Z"] = int(utc_z_mask.sum())
    anomalies["created_at_contains_plus00"] = int(utc_offset_mask.sum())
    anomalies["created_at_utc_by_source"] = (
        orders.assign(is_utc=utc_z_mask | utc_offset_mask)
        .groupby(["source_system", "is_utc"])
        .size()
        .to_dict()
    )
    # Convert tuple keys to strings for JSON serialization
    anomalies["created_at_utc_by_source"] = {str(k): int(v) for k, v in anomalies["created_at_utc_by_source"].items()}

    # Sample timestamp formats per source_system
    anomalies["timestamp_samples"] = {
        ss: orders.loc[orders["source_system"] == ss, "created_at"].head(5).tolist()
        for ss in orders["source_system"].dropna().unique()
    }

    # 4. Status & Refunds
    anomalies["status_counts"] = orders["status"].value_counts(dropna=False).to_dict()
    anomalies["is_test_counts"] = orders["is_test"].value_counts(dropna=False).to_dict()
    refund_rows = orders[orders["status"] == "REFUNDED"]
    anomalies["refund_rows_count"] = int(len(refund_rows))
    anomalies["refund_ids_ending_in_R"] = int(refund_rows["order_id"].astype(str).str.endswith("-R").sum())
    stripped_ids = refund_rows["order_id"].astype(str).str.replace(r"-R$", "", regex=True)
    non_refund_ids = set(orders.loc[orders["status"] != "REFUNDED", "order_id"].astype(str))
    anomalies["refunds_matching_original_order"] = int(stripped_ids.isin(non_refund_ids).sum())
    anomalies["refunds_orphan_count"] = int((~stripped_ids.isin(non_refund_ids)).sum())
    anomalies["refund_gmv_min_max"] = [float(refund_rows["gmv"].min()), float(refund_rows["gmv"].max())] if not refund_rows.empty else []
    anomalies["refund_is_test_counts"] = refund_rows["is_test"].value_counts(dropna=False).to_dict()

    # Check negative GMV outside REFUNDED
    non_refund_neg_gmv = orders[(orders["status"] != "REFUNDED") & (orders["gmv"] <= 0)]
    anomalies["non_refund_nonpositive_gmv"] = int(len(non_refund_neg_gmv))

    # 5. Referential integrity
    anomalies["orders_missing_customer_fk"] = int((~orders["customer_id"].isin(customers["customer_id"])).sum())
    anomalies["orders_missing_store_fk"] = int((~orders["store_id"].isin(stores["store_id"])).sum())
    anomalies["orders_missing_rider_fk"] = int((~orders["rider_id"].isin(riders["rider_id"])).sum())

    # 6. Promo codes & delivery metrics
    anomalies["promo_code_counts"] = orders["promo_code"].value_counts(dropna=False).to_dict()
    anomalies["promised_minutes_counts"] = orders["promised_minutes"].value_counts(dropna=False).to_dict()
    anomalies["delivered_minutes_nulls_by_status"] = (
        orders["delivered_minutes"].isna().groupby(orders["status"]).sum().to_dict()
    )
    anomalies["delivered_minutes_min_max"] = [
        float(orders["delivered_minutes"].min()),
        float(orders["delivered_minutes"].max()),
    ]

    return anomalies


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    orders = pd.read_csv(RAW_FILES["orders"])
    customers = pd.read_csv(RAW_FILES["customers"])
    riders = pd.read_csv(RAW_FILES["riders"])
    stores = pd.read_csv(RAW_FILES["stores"])
    experiment = pd.read_csv(RAW_FILES["experiment_assignment"])
    cost_rider = pd.read_csv(RAW_FILES["cost_rider_by_hour"])
    with open(RAW_FILES["cost_sheet"], "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    profiles = {
        "orders": profile_dataframe("orders.csv", orders),
        "customers": profile_dataframe("customers.csv", customers),
        "riders": profile_dataframe("riders.csv", riders),
        "stores": profile_dataframe("stores.csv", stores),
        "experiment_assignment": profile_dataframe("experiment_assignment.csv", experiment),
        "cost_rider_by_hour": profile_dataframe("cost_rider_by_hour.csv", cost_rider),
    }

    anomalies = inspect_orders_anomalies(orders, customers, stores, riders)

    # Experiment & customer checks
    exp_checks = {
        "experiment_groups": experiment["experiment_group"].value_counts(dropna=False).to_dict(),
        "assigned_at_values": experiment["assigned_at"].value_counts(dropna=False).to_dict(),
        "customers_in_experiment": int(customers["customer_id"].isin(experiment["customer_id"]).sum()),
        "experiment_missing_customer": int((~experiment["customer_id"].isin(customers["customer_id"])).sum()),
        "customer_signup_min_max": [str(customers["signup_date"].min()), str(customers["signup_date"].max())],
    }

    report = {
        "profiles": profiles,
        "anomalies": anomalies,
        "experiment_checks": exp_checks,
        "cost_sheet": cost_sheet,
    }

    out_json = PROCESSED_DIR / "phase1_profile.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)

    print(f"Saved Phase 1 profile to {out_json}")
    print("\n=== ROW COUNTS ===")
    for k, v in profiles.items():
        print(f"  {k}: {v['row_count']} rows, {v['column_count']} cols, {v['exact_duplicate_rows']} exact dups")
    print("\n=== KEY ANOMALIES ===")
    for k, v in anomalies.items():
        print(f"  {k}: {v}")
    print("\n=== EXPERIMENT CHECKS ===")
    for k, v in exp_checks.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
