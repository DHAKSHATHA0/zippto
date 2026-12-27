"""Phase 13.2 Stockout Risk Intelligence tests."""

from datetime import datetime, timezone
import pandas as pd

from src.stockout_intelligence.risk_engine import evaluate_stockout_risks
from tests.saas_test_helpers import make_test_client, register_and_login


def _make_sales_history(days: int = 20, qty_per_day: float = 10.0) -> pd.DataFrame:
    dates = pd.date_range("2026-10-01", periods=days, freq="D")
    return pd.DataFrame([
        {
            "transaction_id": f"T{i}",
            "store_id": "S1",
            "product_id": "P_CRIT",
            "category": "Dairy",
            "transaction_timestamp": d.strftime("%Y-%m-%dT10:00:00Z"),
            "quantity": qty_per_day,
            "gross_amount": qty_per_day * 50.0,
            "net_amount": qty_per_day * 50.0,
            "status": "COMPLETED",
            "currency": "INR",
        }
        for i, d in enumerate(dates)
    ])


def test_risk_classifications_missing_negative_stale_zero_and_lead_time():
    ref = datetime(2026, 10, 21, 12, 0, tzinfo=timezone.utc)
    tx_crit = _make_sales_history(20, 10.0)
    # Historical fallback SKU (<14 days)
    tx_fb = _make_sales_history(5, 4.0).assign(product_id="P_HIST")
    # Zero demand SKU
    tx_zero = pd.DataFrame([
        {"transaction_id": "TZ", "store_id": "S1", "product_id": "P_ZERO", "category": "Snacks", "transaction_timestamp": "2026-10-15T10:00:00Z", "quantity": 0, "gross_amount": 0, "net_amount": 0, "status": "COMPLETED", "currency": "INR"}
    ])
    # Missing inventory SKU
    tx_miss = _make_sales_history(5, 5.0).assign(product_id="P_MISS")

    tx_all = pd.concat([tx_crit, tx_fb, tx_zero, tx_miss], ignore_index=True)
    inv = pd.DataFrame([
        # Critical: 15 units / 10/day = 1.5 days < 5d lead time
        {"store_id": "S1", "product_id": "P_CRIT", "available_quantity": 15.0, "reserved_quantity": 2.0, "supplier_lead_time_days": 5.0, "safety_stock": 10.0, "snapshot_timestamp": "2026-10-20T10:00:00Z"},
        # Historical fallback + High/Low
        {"store_id": "S1", "product_id": "P_HIST", "available_quantity": 16.0, "supplier_lead_time_days": 3.0, "safety_stock": 8.0, "snapshot_timestamp": "2026-10-20T10:00:00Z"},
        # Zero demand -> LOW
        {"store_id": "S1", "product_id": "P_ZERO", "available_quantity": 50.0, "supplier_lead_time_days": 3.0, "snapshot_timestamp": "2026-10-20T10:00:00Z"},
        # Negative stock -> CRITICAL anomaly
        {"store_id": "S1", "product_id": "P_NEG", "available_quantity": -3.0, "supplier_lead_time_days": 3.0, "snapshot_timestamp": "2026-10-20T10:00:00Z"},
        # Stale snapshot (>7d) + missing lead time -> INSUFFICIENT_DATA
        {"store_id": "S1", "product_id": "P_STALE", "available_quantity": 25.0, "snapshot_timestamp": "2026-10-01T10:00:00Z"},
    ])
    tx_all = pd.concat([tx_all, _make_sales_history(5, 2.0).assign(product_id="P_STALE")], ignore_index=True)

    res = evaluate_stockout_risks(tx_all, inv, business_id="B1", currency="INR", gross_margin_rate=0.25, reference_time=ref)
    by_p = {i.product_id: i for i in res["items"]}

    assert by_p["P_CRIT"].risk_level == "CRITICAL"
    assert by_p["P_CRIT"].demand_source == "forecast"
    assert by_p["P_CRIT"].estimated_lost_units is not None and by_p["P_CRIT"].estimated_lost_sales > 0

    assert by_p["P_HIST"].demand_source == "historical_fallback"
    assert by_p["P_HIST"].risk_level == "HIGH"  # 16 <= 4*3 + 8 = 20

    assert by_p["P_ZERO"].risk_level == "LOW"
    assert by_p["P_ZERO"].days_of_inventory is None

    assert by_p["P_NEG"].risk_level == "CRITICAL"
    assert any("Negative" in w for w in by_p["P_NEG"].data_quality_warnings)

    assert by_p["P_MISS"].risk_level == "INSUFFICIENT_DATA"
    assert any("Missing inventory" in w for w in by_p["P_MISS"].data_quality_warnings)

    assert by_p["P_STALE"].is_stale_snapshot is True
    assert by_p["P_STALE"].lead_time_known is False
    assert by_p["P_STALE"].risk_level == "INSUFFICIENT_DATA"


def test_stockout_api_and_tenant_isolation(tmp_path):
    with make_test_client(tmp_path) as client:
        owner = register_and_login(client, "stk@co.com", "Stock Owner")
        other = register_and_login(client, "othstk@co.com", "Other")
        bid = client.post("/api/v1/businesses", headers=owner["headers"], json={"business_name": "StkCo"}).json()["business_id"]

        sales_csv = _make_sales_history(16, 10.0).to_csv(index=False).encode("utf-8")
        inv_csv = (
            b"store_id,product_id,available_quantity,snapshot_timestamp\n"
            b"S1,P_CRIT,10,2026-10-16T10:00:00Z\n"
        )
        assert client.post(
            f"/api/v1/businesses/{bid}/imports", headers=owner["headers"],
            data={"dataset_type": "sales_transactions"}, files={"file": ("s.csv", sales_csv, "text/csv")},
        ).status_code == 201
        assert client.post(
            f"/api/v1/businesses/{bid}/imports", headers=owner["headers"],
            data={"dataset_type": "inventory"}, files={"file": ("i.csv", inv_csv, "text/csv")},
        ).status_code == 201

        assert client.get(f"/api/v1/businesses/{bid}/inventory/stockout-risks?default_lead_time_days=4", headers=owner["headers"]).status_code == 200
        assert client.get(f"/api/v1/businesses/{bid}/inventory/coverage?default_lead_time_days=4", headers=owner["headers"]).status_code == 200
        assert client.get(f"/api/v1/businesses/{bid}/inventory/stockout-summary?default_lead_time_days=4", headers=owner["headers"]).status_code == 200

        # Cross-tenant blocked
        assert client.get(f"/api/v1/businesses/{bid}/inventory/stockout-risks", headers=other["headers"]).status_code == 403
