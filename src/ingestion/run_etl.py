"""Phase 2: Reproducible ETL pipeline orchestrator."""

import sys
from pathlib import Path

import duckdb
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import PROCESSED_DIR, RAW_FILES, REPORTS_DIR
from src.cleaning.build_analytics_table import build_analytics_table
from src.cleaning.deduplicate import deduplicate_orders
from src.cleaning.normalize_cities import normalize_cities
from src.cleaning.normalize_timestamps import normalize_timestamps
from src.cleaning.process_refunds import process_refunds
from src.cleaning.quality_audit import build_audit_dataframe, write_phase2_reports
from src.cleaning.remove_test_orders import remove_test_orders
from src.cleaning.validate_foreign_keys import validate_foreign_keys


def run_etl() -> dict:
    """Execute the full Phase 2 cleaning pipeline and write CSVs, DuckDB, and audit reports."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/8] Loading raw datasets...")
    raw_orders = pd.read_csv(RAW_FILES["orders"])
    customers = pd.read_csv(RAW_FILES["customers"])
    riders = pd.read_csv(RAW_FILES["riders"])
    stores = pd.read_csv(RAW_FILES["stores"])
    experiment = pd.read_csv(RAW_FILES["experiment_assignment"])
    cost_rider = pd.read_csv(RAW_FILES["cost_rider_by_hour"])

    raw_count = len(raw_orders)
    raw_test_count = int(raw_orders["is_test"].fillna(False).astype(bool).sum())
    print(f"      Loaded {raw_count:,} raw order rows.")

    print("[2/8] Normalizing timestamps (UTC -> Asia/Kolkata; naive IST localized)...")
    ts_orders, ts_stats = normalize_timestamps(raw_orders)
    print(f"      UTC rows converted: {ts_stats['utc_rows']:,}; Naive IST localized: {ts_stats['naive_ist_rows']:,}")

    print("[3/8] Deduplicating by order_id...")
    dedup_orders, dup_removed_df, dedup_stats = deduplicate_orders(ts_orders)
    print(
        f"      Duplicate IDs: {dedup_stats['duplicate_order_ids']:,}; "
        f"Extra rows removed: {dedup_stats['extra_duplicate_rows_removed']:,}"
    )

    print("[4/8] Normalizing city names...")
    city_orders, city_stats = normalize_cities(dedup_orders)
    print(
        f"      Transformed {city_stats['transformed_rows']:,} rows; "
        f"Canonical cities: {city_stats['canonical_distinct_cities']}"
    )

    print("[5/8] Excluding test orders (is_test == True)...")
    non_test_orders, test_excluded_df, test_stats = remove_test_orders(city_orders)
    print(f"      Excluded {test_stats['test_rows_excluded']:,} unique test orders.")

    print("[6/8] Processing REFUNDED records and linking to original orders...")
    cleaned_orders, refunds_df, order_refunds_df, refund_stats = process_refunds(non_test_orders)
    print(
        f"      Refund rows: {refund_stats['total_refund_rows']:,}; "
        f"Orphans: {refund_stats['orphan_refund_rows']:,}; "
        f"Refunded GMV: {refund_stats['total_refunded_gmv_inr']:,.2f} INR"
    )

    print("[7/8] Validating foreign keys and building analytical_orders...")
    fk_stats = validate_foreign_keys(cleaned_orders, customers, riders, stores, experiment)
    analytical_orders, analytics_stats = build_analytics_table(
        cleaned_orders, order_refunds_df, stores, experiment, cost_rider
    )
    print(f"      analytical_orders: {analytics_stats['analytical_delivered_orders']:,} delivered rows.")

    # Combine excluded records (duplicates + test orders)
    excluded_records = pd.concat([dup_removed_df, test_excluded_df], ignore_index=True)

    # Save processed CSVs (drop tz-aware dtype formatting issues by keeping ISO string alongside)
    cleaned_orders_out = cleaned_orders.copy()
    cleaned_orders_out["created_at_ist"] = cleaned_orders_out["created_at_ist_iso"]
    refunds_out = refunds_df.copy()
    refunds_out["created_at_ist"] = refunds_out["created_at_ist_iso"]
    analytical_out = analytical_orders.copy()
    analytical_out["created_at_ist"] = analytical_out["created_at_ist_iso"]
    excluded_out = excluded_records.copy()
    excluded_out["created_at_ist"] = excluded_out["created_at_ist_iso"]

    cleaned_orders_out.to_csv(PROCESSED_DIR / "cleaned_orders.csv", index=False)
    refunds_out.to_csv(PROCESSED_DIR / "refunds_cleaned.csv", index=False)
    order_refunds_df.to_csv(PROCESSED_DIR / "order_refunds.csv", index=False)
    excluded_out.to_csv(PROCESSED_DIR / "excluded_records.csv", index=False)
    analytical_out.to_csv(PROCESSED_DIR / "analytical_orders.csv", index=False)

    print("[8/8] Writing DuckDB analytical warehouse and reconciling totals...")
    db_path = PROCESSED_DIR / "zippto_analytics.duckdb"
    if db_path.exists():
        db_path.unlink()

    con = duckdb.connect(str(db_path))
    try:
        con.register("v_cleaned_orders", cleaned_orders_out)
        con.register("v_refunds", refunds_out)
        con.register("v_order_refunds", order_refunds_df)
        con.register("v_analytical_orders", analytical_out)
        con.register("v_customers", customers)
        con.register("v_riders", riders)
        con.register("v_stores", stores)
        con.register("v_experiment", experiment)
        con.register("v_cost_rider", cost_rider)

        con.execute("CREATE TABLE cleaned_orders AS SELECT * FROM v_cleaned_orders")
        con.execute("CREATE TABLE refunds AS SELECT * FROM v_refunds")
        con.execute("CREATE TABLE order_refunds AS SELECT * FROM v_order_refunds")
        con.execute("CREATE TABLE analytical_orders AS SELECT * FROM v_analytical_orders")
        con.execute("CREATE TABLE customers AS SELECT * FROM v_customers")
        con.execute("CREATE TABLE riders AS SELECT * FROM v_riders")
        con.execute("CREATE TABLE stores AS SELECT * FROM v_stores")
        con.execute("CREATE TABLE experiment_assignment AS SELECT * FROM v_experiment")
        con.execute("CREATE TABLE cost_rider_by_hour AS SELECT * FROM v_cost_rider")

        duck_sums = con.execute(
            """
            SELECT
                COUNT(*) AS cnt,
                ROUND(SUM(gmv), 2) AS gross_gmv,
                ROUND(SUM(refunded_gmv_inr), 2) AS refunded_gmv,
                ROUND(SUM(net_gmv), 2) AS net_gmv
            FROM analytical_orders
            """
        ).fetchone()
    finally:
        con.close()

    pandas_gross = round(float(analytical_orders["gmv"].sum()), 2)
    pandas_refunded = round(float(analytical_orders["refunded_gmv_inr"].sum()), 2)
    pandas_net = round(float(analytical_orders["net_gmv"].sum()), 2)

    reconciled = (
        int(duck_sums[0]) == len(analytical_orders)
        and abs(float(duck_sums[1]) - pandas_gross) < 0.01
        and abs(float(duck_sums[2]) - pandas_refunded) < 0.01
        and abs(float(duck_sums[3]) - pandas_net) < 0.01
    )
    if not reconciled:
        raise AssertionError(f"Pandas vs DuckDB reconciliation failed! DuckDB={duck_sums}, Pandas={(len(analytical_orders), pandas_gross, pandas_refunded, pandas_net)}")

    reconciliation = {
        "pandas_rows": int(len(analytical_orders)),
        "duckdb_rows": int(duck_sums[0]),
        "pandas_gross_gmv": pandas_gross,
        "duckdb_gross_gmv": float(duck_sums[1]),
        "pandas_refunded_gmv": pandas_refunded,
        "duckdb_refunded_gmv": float(duck_sums[2]),
        "pandas_net_gmv": pandas_net,
        "duckdb_net_gmv": float(duck_sums[3]),
        "status": "PASSED",
    }

    audit_rows = [
        {
            "issue_name": "Mixed UTC and IST timestamps",
            "dataset": "orders.csv",
            "original_row_count": raw_count,
            "affected_row_count": ts_stats["utc_rows"],
            "rows_removed": 0,
            "rows_transformed": ts_stats["utc_rows"],
            "final_row_count": ts_stats["total_rows"],
            "cleaning_rule": "Convert legacy_pos UTC ('Z') to Asia/Kolkata; localize app naive timestamps to Asia/Kolkata",
            "validation_status": "PASSED",
        },
        {
            "issue_name": "Duplicate order_id records",
            "dataset": "orders.csv",
            "original_row_count": raw_count,
            "affected_row_count": dedup_stats["rows_in_duplicate_groups"],
            "rows_removed": dedup_stats["extra_duplicate_rows_removed"],
            "rows_transformed": 0,
            "final_row_count": dedup_stats["final_rows"],
            "cleaning_rule": "Verify attribute consistency; retain canonical row preferring app over legacy_pos",
            "validation_status": "PASSED",
        },
        {
            "issue_name": "Non-canonical city spellings",
            "dataset": "orders.csv",
            "original_row_count": dedup_stats["final_rows"],
            "affected_row_count": city_stats["transformed_rows"],
            "rows_removed": 0,
            "rows_transformed": city_stats["transformed_rows"],
            "final_row_count": city_stats["total_rows"],
            "cleaning_rule": "Map 13 variants to Bengaluru, Mumbai, Gurugram, Hyderabad; preserve original_city",
            "validation_status": "PASSED",
        },
        {
            "issue_name": "Test order exclusion",
            "dataset": "orders.csv",
            "original_row_count": city_stats["total_rows"],
            "affected_row_count": test_stats["test_rows_excluded"],
            "rows_removed": test_stats["test_rows_excluded"],
            "rows_transformed": 0,
            "final_row_count": test_stats["final_non_test_rows"],
            "cleaning_rule": "Exclude is_test == True into excluded_records.csv",
            "validation_status": "PASSED",
        },
        {
            "issue_name": "Refund linkage & separation",
            "dataset": "orders.csv",
            "original_row_count": test_stats["final_non_test_rows"],
            "affected_row_count": refund_stats["total_refund_rows"],
            "rows_removed": refund_stats["total_refund_rows"],
            "rows_transformed": refund_stats["total_refund_rows"],
            "final_row_count": refund_stats["remaining_order_rows"],
            "cleaning_rule": "Extract REFUNDED rows, strip -R suffix, link to original order_id, aggregate in order_refunds",
            "validation_status": "PASSED",
        },
        {
            "issue_name": "Foreign key validation",
            "dataset": "cleaned_orders",
            "original_row_count": refund_stats["remaining_order_rows"],
            "affected_row_count": 0,
            "rows_removed": 0,
            "rows_transformed": 0,
            "final_row_count": refund_stats["remaining_order_rows"],
            "cleaning_rule": "Verify customer_id, rider_id, store_id, and experiment_assignment FKs",
            "validation_status": fk_stats["status"],
        },
        {
            "issue_name": "Delivery status filtering (DELIVERED)",
            "dataset": "cleaned_orders",
            "original_row_count": analytics_stats["cleaned_orders_input"],
            "affected_row_count": analytics_stats["cancelled_orders_excluded_from_analytical"],
            "rows_removed": analytics_stats["cancelled_orders_excluded_from_analytical"],
            "rows_transformed": 0,
            "final_row_count": analytics_stats["analytical_delivered_orders"],
            "cleaning_rule": "Filter analytical_orders to DELIVERED; keep CANCELLED in cleaned_orders",
            "validation_status": "PASSED",
        },
    ]

    summary = {
        "raw_orders_count": raw_count,
        "raw_test_rows_count": raw_test_count,
        "timestamps": ts_stats,
        "deduplication": dedup_stats,
        "cities": city_stats,
        "test_orders": test_stats,
        "refunds": refund_stats,
        "foreign_keys": fk_stats,
        "analytics": analytics_stats,
        "reconciliation": reconciliation,
    }

    audit_df = build_audit_dataframe(audit_rows)
    write_phase2_reports(
        audit_df=audit_df,
        summary=summary,
        audit_csv_path=PROCESSED_DIR / "data_quality_audit.csv",
        audit_json_path=PROCESSED_DIR / "phase2_audit.json",
        report_md_path=REPORTS_DIR / "phase2_data_quality_report.md",
    )
    print("ETL pipeline completed successfully!")
    return summary


if __name__ == "__main__":
    run_etl()
