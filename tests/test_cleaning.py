"""Unit tests for Phase 2 cleaning functions."""

import sys
from pathlib import Path
import pandas as pd
import pytest

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from src.cleaning.deduplicate import deduplicate_orders
from src.cleaning.normalize_cities import normalize_cities
from src.cleaning.normalize_timestamps import normalize_timestamps
from src.cleaning.process_refunds import process_refunds
from src.cleaning.remove_test_orders import remove_test_orders


def test_deduplicate_prefers_app_and_catches_mismatch():
    df = pd.DataFrame([
        {
            "order_id": "O1", "customer_id": "C1", "store_id": "S1", "rider_id": "R1",
            "status": "DELIVERED", "gmv": 100.0, "discount": 0.0, "delivery_fee": 15.0,
            "is_test": False, "source_system": "legacy_pos",
        },
        {
            "order_id": "O1", "customer_id": "C1", "store_id": "S1", "rider_id": "R1",
            "status": "DELIVERED", "gmv": 100.0, "discount": 0.0, "delivery_fee": 15.0,
            "is_test": False, "source_system": "app",
        },
    ])
    deduped, removed, stats = deduplicate_orders(df)
    assert len(deduped) == 1
    assert deduped.loc[0, "source_system"] == "app"
    assert len(removed) == 1
    assert stats["extra_duplicate_rows_removed"] == 1


def test_normalize_timestamps_utc_vs_ist():
    df = pd.DataFrame([
        {"created_at": "2026-09-28T00:00:00Z", "source_system": "legacy_pos"},
        {"created_at": "2026-09-28 00:00:00", "source_system": "app"},
    ])
    out, stats = normalize_timestamps(df)
    assert stats["utc_rows"] == 1
    assert stats["naive_ist_rows"] == 1
    assert out.loc[0, "created_at_ist"].hour == 5
    assert out.loc[0, "created_at_ist"].minute == 30
    assert out.loc[1, "created_at_ist"].hour == 0


def test_normalize_cities_and_unknown_flag():
    df = pd.DataFrame({"city": ["BLR", "Bombay", "Gurgaon", "Hyd"]})
    out, stats = normalize_cities(df)
    assert out["city"].tolist() == ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    assert stats["transformed_rows"] == 4

    bad = pd.DataFrame({"city": ["Chennai"]})
    with pytest.raises(ValueError):
        normalize_cities(bad)


def test_process_refunds_and_test_removal():
    df = pd.DataFrame([
        {"order_id": "O1", "status": "DELIVERED", "gmv": 500.0, "is_test": False, "created_at_ist_iso": "2026-10-01 01:00:00+0530"},
        {"order_id": "O1-R", "status": "REFUNDED", "gmv": -150.0, "is_test": False, "created_at_ist_iso": "2026-10-01 02:00:00+0530"},
        {"order_id": "O2", "status": "DELIVERED", "gmv": 200.0, "is_test": True, "created_at_ist_iso": "2026-10-01 01:00:00+0530"},
    ])
    non_test, excluded, _ = remove_test_orders(df)
    assert len(non_test) == 2
    assert len(excluded) == 1
    orders_only, refunds, order_refunds, r_stats = process_refunds(non_test)
    assert len(orders_only) == 1
    assert len(refunds) == 1
    assert order_refunds.loc[0, "refunded_gmv_inr"] == 150.0
    assert r_stats["orphan_refund_rows"] == 0
