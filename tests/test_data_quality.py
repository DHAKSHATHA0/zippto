"""End-to-end data quality assertions on Phase 2 processed outputs and DuckDB warehouse."""

import json
import sys
from pathlib import Path

import duckdb
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import CANONICAL_CITIES, PROCESSED_DIR, RAW_FILES


def test_raw_orders_untouched():
    raw = pd.read_csv(RAW_FILES["orders"])
    assert len(raw) == 340249


def test_phase2_audit_expectations():
    with open(PROCESSED_DIR / "phase2_audit.json", "r", encoding="utf-8") as f:
        audit = json.load(f)

    assert audit["raw_orders_count"] == 340249
    assert audit["deduplication"]["duplicate_order_ids"] == 3702
    assert audit["deduplication"]["rows_in_duplicate_groups"] == 7404
    assert audit["deduplication"]["extra_duplicate_rows_removed"] == 3702
    assert audit["timestamps"]["utc_rows"] == 102224
    assert audit["timestamps"]["naive_ist_rows"] == 238025
    assert audit["raw_test_rows_count"] == 917
    assert audit["refunds"]["orphan_refund_rows"] == 0
    assert audit["foreign_keys"]["status"] == "PASSED"
    assert audit["reconciliation"]["status"] == "PASSED"


def test_cleaned_and_analytical_orders():
    cleaned = pd.read_csv(PROCESSED_DIR / "cleaned_orders.csv")
    analytical = pd.read_csv(PROCESSED_DIR / "analytical_orders.csv")
    refunds = pd.read_csv(PROCESSED_DIR / "refunds_cleaned.csv")
    customers = pd.read_csv(RAW_FILES["customers"])
    riders = pd.read_csv(RAW_FILES["riders"])
    stores = pd.read_csv(RAW_FILES["stores"])

    # Unique canonical order IDs
    assert cleaned["order_id"].is_unique
    assert analytical["order_id"].is_unique

    # No test orders
    assert not cleaned["is_test"].astype(bool).any()
    assert not analytical["is_test"].astype(bool).any()

    # Analytical orders are DELIVERED only, no REFUNDED rows
    assert set(analytical["status"].unique()) == {"DELIVERED"}
    assert "REFUNDED" not in set(cleaned["status"].unique())

    # Canonical cities
    assert set(analytical["city"].unique()).issubset(set(CANONICAL_CITIES))

    # IST timestamps (+0530)
    assert analytical["created_at_ist"].astype(str).str.endswith("+0530").all()

    # Foreign keys valid
    assert analytical["customer_id"].isin(customers["customer_id"]).all()
    assert analytical["rider_id"].isin(riders["rider_id"]).all()
    assert analytical["store_id"].isin(stores["store_id"]).all()

    # Refunds linked cleanly
    assert refunds["is_valid_linkage"].all()
    assert (~refunds["is_orphan"]).all()


def test_duckdb_reconciliation():
    analytical = pd.read_csv(PROCESSED_DIR / "analytical_orders.csv")
    con = duckdb.connect(str(PROCESSED_DIR / "zippto_analytics.duckdb"), read_only=True)
    try:
        cnt, gross, ref, net = con.execute(
            "SELECT COUNT(*), ROUND(SUM(gmv), 2), ROUND(SUM(refunded_gmv_inr), 2), ROUND(SUM(net_gmv), 2) FROM analytical_orders"
        ).fetchone()
    finally:
        con.close()

    assert cnt == len(analytical)
    assert abs(float(gross) - round(float(analytical["gmv"].sum()), 2)) < 0.01
    assert abs(float(ref) - round(float(analytical["refunded_gmv_inr"].sum()), 2)) < 0.01
    assert abs(float(net) - round(float(analytical["net_gmv"].sum()), 2)) < 0.01
