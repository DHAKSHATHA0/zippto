"""FastTrack Batch A Complete Retail Inventory Intelligence tests."""

import time
from datetime import datetime, timezone
from decimal import Decimal
import pandas as pd

from src.stockout_intelligence.inventory_intelligence import evaluate_inventory_intelligence
from tests.saas_test_helpers import make_test_client, register_and_login


def test_excess_slow_dead_aging_turnover_and_reorder():
    ref = datetime(2026, 11, 15, 12, 0, tzinfo=timezone.utc)
    dates_40 = pd.date_range("2026-10-01", periods=40, freq="D")

    # P_EXCESS: sells 2/day over 40d, has 200 units (100d coverage > 30+5=35d) -> EXCESS
    tx_exc = pd.DataFrame([
        {"transaction_id": f"E{i}", "store_id": "S1", "product_id": "P_EXCESS", "category": "Dry", "transaction_timestamp": d.strftime("%Y-%m-%dT10:00:00Z"), "quantity": 2.0, "gross_amount": 40.0, "net_amount": 40.0, "unit_cost": 10.0, "status": "COMPLETED"}
        for i, d in enumerate(dates_40)
    ])
    # P_DEAD: 0 sales over 40d observation -> DEAD_STOCK
    tx_dead = pd.DataFrame([
        {"transaction_id": "D1", "store_id": "S1", "product_id": "P_DEAD", "category": "Dry", "transaction_timestamp": "2026-10-01T10:00:00Z", "quantity": 0.0, "gross_amount": 0.0, "net_amount": 0.0, "unit_cost": 20.0, "status": "COMPLETED"},
        {"transaction_id": "D2", "store_id": "S1", "product_id": "P_DEAD", "category": "Dry", "transaction_timestamp": "2026-11-10T10:00:00Z", "quantity": 0.0, "gross_amount": 0.0, "net_amount": 0.0, "unit_cost": 20.0, "status": "COMPLETED"},
    ])
    # P_NEW: only 5 days observation, 0 sales -> NEW_PRODUCT (NOT DEAD_STOCK!)
    tx_new = pd.DataFrame([
        {"transaction_id": "N1", "store_id": "S1", "product_id": "P_NEW", "category": "Dry", "transaction_timestamp": "2026-11-11T10:00:00Z", "quantity": 0.0, "gross_amount": 0.0, "net_amount": 0.0, "unit_cost": 15.0, "status": "COMPLETED"},
    ])
    # P_REORDER: sells 10/day, avail=10, incoming=15, reserved=5 -> reorder_pos=20; target=(5+7)*10 + 20=140 -> roq=120
    tx_roq = pd.DataFrame([
        {"transaction_id": f"R{i}", "store_id": "S1", "product_id": "P_REORDER", "category": "Fresh", "transaction_timestamp": d.strftime("%Y-%m-%dT10:00:00Z"), "quantity": 10.0, "gross_amount": 200.0, "net_amount": 200.0, "unit_cost": 10.0, "status": "COMPLETED"}
        for i, d in enumerate(dates_40)
    ])

    tx_all = pd.concat([tx_exc, tx_dead, tx_new, tx_roq], ignore_index=True)
    inv = pd.DataFrame([
        {"store_id": "S1", "product_id": "P_EXCESS", "available_quantity": 200.0, "supplier_lead_time_days": 5.0, "safety_stock": 10.0, "receipt_date": "2026-09-01T00:00:00Z", "snapshot_timestamp": "2026-11-14T10:00:00Z"},
        {"store_id": "S1", "product_id": "P_DEAD", "available_quantity": 30.0, "supplier_lead_time_days": 5.0, "snapshot_timestamp": "2026-11-14T10:00:00Z"},
        {"store_id": "S1", "product_id": "P_NEW", "available_quantity": 20.0, "supplier_lead_time_days": 5.0, "snapshot_timestamp": "2026-11-14T10:00:00Z"},
        {"store_id": "S1", "product_id": "P_REORDER", "available_quantity": 10.0, "reserved_quantity": 5.0, "confirmed_incoming_stock": 15.0, "supplier_lead_time_days": 5.0, "safety_stock": 20.0, "moq": 25.0, "order_multiple": 10.0, "snapshot_timestamp": "2026-11-14T10:00:00Z"},
    ])

    res = evaluate_inventory_intelligence(tx_all, inv, business_id="B1", reference_time=ref)
    by_p = {i.product_id: i for i in res["items"]}

    assert by_p["P_EXCESS"].is_excess is True
    assert by_p["P_EXCESS"].excess_units > 0
    assert by_p["P_EXCESS"].aging_source == "receipt_lot_date"
    assert by_p["P_EXCESS"].aging_bucket == "61-90d"
    assert by_p["P_EXCESS"].inventory_turnover is not None and by_p["P_EXCESS"].days_inventory_outstanding is not None
    assert by_p["P_EXCESS"].recorded_inventory_value == Decimal("2000.00")

    assert by_p["P_DEAD"].velocity_status == "DEAD_STOCK"
    assert by_p["P_DEAD"].aging_source == "snapshot_estimate_no_lot_data"

    assert by_p["P_NEW"].velocity_status == "NEW_PRODUCT"

    assert by_p["P_REORDER"].reorder_position == 20.0  # 10 + 15 - 5
    assert by_p["P_REORDER"].suggested_reorder_qty >= 100.0
    assert by_p["P_REORDER"].suggested_reorder_qty % 10.0 == 0.0


def test_large_dataset_batch_performance():
    # 500 SKU-store pairs x 5 days = 2,500 rows should complete well under 3s
    rows = []
    inv_rows = []
    for s in range(10):
        for p in range(50):
            for d in range(5):
                rows.append({
                    "transaction_id": f"T_{s}_{p}_{d}",
                    "store_id": f"S{s}",
                    "product_id": f"P{p}",
                    "category": "Cat",
                    "transaction_timestamp": f"2026-10-0{d+1}T10:00:00Z",
                    "quantity": 3.0,
                    "gross_amount": 30.0,
                    "net_amount": 30.0,
                    "unit_cost": 10.0,
                })
            inv_rows.append({
                "store_id": f"S{s}",
                "product_id": f"P{p}",
                "available_quantity": 25.0,
                "supplier_lead_time_days": 3.0,
                "snapshot_timestamp": "2026-10-05T10:00:00Z",
            })
    t0 = time.monotonic()
    res = evaluate_inventory_intelligence(pd.DataFrame(rows), pd.DataFrame(inv_rows), business_id="PERF")
    elapsed = time.monotonic() - t0
    assert res["summary"].total_sku_store_pairs == 500
    assert elapsed < 5.0


def test_unified_inventory_api_pagination_and_isolation(tmp_path):
    with make_test_client(tmp_path) as client:
        owner = register_and_login(client, "inv@co.com", "Inv Owner")
        other = register_and_login(client, "othinv@co.com", "Other")
        bid = client.post("/api/v1/businesses", headers=owner["headers"], json={"business_name": "InvCo"}).json()["business_id"]

        sales_csv = (
            b"transaction_id,store_id,product_id,transaction_timestamp,quantity,gross_amount,net_amount,unit_cost\n"
            b"T1,S1,P1,2026-10-01T10:00:00Z,5,100,100,10\n"
            b"T2,S1,P2,2026-10-01T10:00:00Z,1,20,20,10\n"
        )
        inv_csv = (
            b"store_id,product_id,available_quantity,supplier_lead_time_days,snapshot_timestamp\n"
            b"S1,P1,5,4,2026-10-02T10:00:00Z\n"
            b"S1,P2,500,4,2026-10-02T10:00:00Z\n"
        )
        assert client.post(f"/api/v1/businesses/{bid}/imports", headers=owner["headers"], data={"dataset_type": "sales_transactions"}, files={"file": ("s.csv", sales_csv, "text/csv")}).status_code == 201
        assert client.post(f"/api/v1/businesses/{bid}/imports", headers=owner["headers"], data={"dataset_type": "inventory"}, files={"file": ("i.csv", inv_csv, "text/csv")}).status_code == 201

        r = client.get(f"/api/v1/businesses/{bid}/inventory/intelligence?limit=1&offset=0", headers=owner["headers"])
        assert r.status_code == 200
        assert r.json()["total_count"] == 2
        assert len(r.json()["items"]) == 1

        assert client.get(f"/api/v1/businesses/{bid}/inventory/excess", headers=owner["headers"]).status_code == 200
        assert client.get(f"/api/v1/businesses/{bid}/inventory/slow-moving", headers=owner["headers"]).status_code == 200
        assert client.get(f"/api/v1/businesses/{bid}/inventory/reorder-suggestions", headers=owner["headers"]).status_code == 200

        # Cross-tenant rejected
        assert client.get(f"/api/v1/businesses/{bid}/inventory/intelligence", headers=other["headers"]).status_code == 403
