"""Comprehensive Phase 12.1 Profitability Metrics Engine tests."""

from decimal import Decimal
import pandas as pd
import pytest

from backend.core.permissions import Role
from backend.core.tenant_context import TenantContext
from backend.database import connection as db_conn
from backend.services.tenant_service import ensure_demo_workspace
from src.profit_intelligence.aggregation_engine import (
    aggregate_by_category,
    aggregate_by_product,
    aggregate_by_store,
)
from src.profit_intelligence.data_adapter import load_tenant_financial_frames
from src.profit_intelligence.exceptions import DataValidationError
from src.profit_intelligence.metric_registry import resolve_capability_profile
from src.profit_intelligence.profitability_engine import compute_profitability
from src.profit_intelligence.trend_engine import compute_trends
from src.profit_intelligence.validation import validate_financial_inputs
from tests.saas_test_helpers import make_test_client, register_and_login


def test_decimal_revenue_cogs_cm_and_operating_profit():
    tx = pd.DataFrame([
        {
            "transaction_id": "T1", "store_id": "S1", "store_name": "Store 1", "city": "Bengaluru",
            "product_id": "P1", "product_name": "Milk", "category": "Dairy",
            "transaction_timestamp": "2026-10-01", "quantity": 2,
            "gross_amount": 100.10, "discount_amount": 10.05, "refund_amount": 5.00, "unit_cost": 30.00,
        },
        {
            "transaction_id": "T2", "store_id": "S1", "store_name": "Store 1", "city": "Bengaluru",
            "product_id": "P2", "product_name": "Bread", "category": "Bakery",
            "transaction_timestamp": "2026-10-02", "quantity": 1,
            "gross_amount": 50.00, "discount_amount": 15.00, "refund_amount": 0.00, "unit_cost": 40.00,
        },
    ])
    op_costs = pd.DataFrame([
        {"store_id": "S1", "cost_category": "packaging", "amount": 10.00, "effective_date": "2026-10-01"},
        {"store_id": "S1", "cost_category": "rent", "amount": 25.00, "effective_date": "2026-10-01"},
    ])
    profile = resolve_capability_profile("SUPERMARKET")
    m = compute_profitability(tx, op_costs, profile)

    assert m.gross_sales == Decimal("150.10")
    assert m.discounts == Decimal("25.05")
    assert m.refunds == Decimal("5.00")
    assert m.net_sales == Decimal("120.05")
    assert m.cogs == Decimal("100.00")  # 2*30 + 1*40
    assert m.gross_profit == Decimal("20.05")
    assert m.variable_costs == Decimal("10.00")
    assert m.fixed_costs == Decimal("25.00")
    assert m.contribution_margin == Decimal("110.05")  # 120.05 - 10.00
    assert m.operating_profit == Decimal("-14.95")     # 20.05 - 35.00
    assert m.contribution_margin != m.operating_profit


def test_zero_revenue_and_missing_cost_validation():
    empty_tx = pd.DataFrame()
    m_empty = compute_profitability(empty_tx, pd.DataFrame(), resolve_capability_profile("GENERAL_RETAIL"))
    assert m_empty.net_sales == Decimal("0.00")
    assert m_empty.gross_margin_pct is None

    # Missing unit_cost must NOT be replaced with 0
    bad_tx = pd.DataFrame([
        {"transaction_id": "T1", "store_id": "S1", "transaction_timestamp": "2026-10-01", "quantity": 1, "gross_amount": 100, "unit_cost": None, "currency": "INR", "timezone": "Asia/Kolkata"}
    ])
    dq = validate_financial_inputs(bad_tx, expected_currency="INR", expected_timezone="Asia/Kolkata")
    assert dq.is_complete is False
    assert "cogs" in dq.incomplete_metrics
    m_inc = compute_profitability(bad_tx, pd.DataFrame(), resolve_capability_profile("GROCERY"))
    assert m_inc.cogs is None
    assert m_inc.gross_profit is None

    # Mixed currencies raise DataValidationError
    mixed = pd.DataFrame([
        {"transaction_id": "T1", "currency": "INR"},
        {"transaction_id": "T2", "currency": "USD"},
    ])
    with pytest.raises(DataValidationError):
        validate_financial_inputs(mixed, expected_currency="INR")

    # Inconsistent timezones flagged
    tz_df = pd.DataFrame([
        {"transaction_id": "T1", "currency": "INR", "timezone": "UTC"},
    ])
    dq_tz = validate_financial_inputs(tz_df, expected_currency="INR", expected_timezone="Asia/Kolkata")
    assert "trends" in dq_tz.incomplete_metrics


def test_store_product_category_aggregations_and_trends():
    tx = pd.DataFrame([
        {"transaction_id": "T1", "store_id": "S1", "product_id": "P1", "product_name": "Discounted Item", "category": "Snacks", "transaction_timestamp": "2026-10-01", "quantity": 2, "gross_amount": 100, "discount_amount": 30, "refund_amount": 0, "unit_cost": 40},
        {"transaction_id": "T2", "store_id": "S2", "product_id": "P2", "product_name": "Refunded Item", "category": "Beverages", "transaction_timestamp": "2026-10-02", "quantity": 1, "gross_amount": 100, "discount_amount": 0, "refund_amount": 20, "unit_cost": 50},
    ])
    op_costs = pd.DataFrame([{"store_id": "S1", "cost_category": "rent", "amount": 20, "effective_date": "2026-10-01"}])
    prof = resolve_capability_profile("GENERAL_RETAIL")

    stores = aggregate_by_store(tx, op_costs, prof)
    assert len(stores) == 2

    prods = {p.product_id: p for p in aggregate_by_product(tx, prof)}
    assert "HIGH_DISCOUNT" in prods["P1"].flags
    assert "NEGATIVE_GROSS_PROFIT" in prods["P1"].flags  # net 70 - cogs 80 = -10
    assert "HIGH_REFUND" in prods["P2"].flags

    cats = aggregate_by_category(tx)
    assert {c.category for c in cats} == {"Snacks", "Beverages"}

    trends = compute_trends(tx, op_costs, prof, granularity="daily")
    assert len(trends) == 2


def test_original_zippto_demo_reconciliation(tmp_path):
    with make_test_client(tmp_path):
        db = next(db_conn.get_db())
        try:
            demo = ensure_demo_workspace(db)
            ctx = TenantContext(user_id="demo", email="demo@zippto.ai", business_id=demo.business_id, role=Role.OWNER, is_demo=True)
            tx, op_costs, profile, _, _ = load_tenant_financial_frames(db, ctx, start_date="2026-09-28", end_date="2026-11-22")

            night_tx = tx[tx["is_night"].astype(bool)]
            day_tx = tx[~tx["is_night"].astype(bool)]

            m_night = compute_profitability(night_tx, op_costs, profile)
            m_day = compute_profitability(day_tx, pd.DataFrame(), profile)

            assert m_night.transaction_count == 29343
            assert m_night.fixed_costs == Decimal("2060800.00")
            assert abs(m_night.operating_profit - Decimal("-714893.05")) <= Decimal("0.50")
            assert abs((m_night.operating_profit / Decimal(29343)) - Decimal("-24.36")) <= Decimal("0.02")
            assert abs((m_day.operating_profit / Decimal(len(day_tx))) - Decimal("94.88")) <= Decimal("0.02")
        finally:
            db.close()


def test_profitability_api_endpoints_and_tenant_isolation(tmp_path):
    with make_test_client(tmp_path) as client:
        owner = register_and_login(client, "p12@co.com", "Owner")
        other = register_and_login(client, "other12@co.com", "Other")
        bid = client.post("/api/v1/businesses", headers=owner["headers"], json={"business_name": "ProfCo", "business_type": "Supermarket"}).json()["business_id"]

        sales_csv = (
            b"transaction_id,store_id,product_id,transaction_timestamp,quantity,gross_amount,discount_amount,net_amount,unit_cost\n"
            b"T1,S1,P1,2026-10-01T10:00:00Z,2,200,20,180,50\n"
            b"T2,S1,P1,2026-10-05T10:00:00Z,1,100,0,100,50\n"
        )
        assert client.post(
            f"/api/v1/businesses/{bid}/imports", headers=owner["headers"],
            data={"dataset_type": "sales_transactions"}, files={"file": ("s.csv", sales_csv, "text/csv")},
        ).status_code == 201

        assert client.get(f"/api/v1/businesses/{bid}/profitability/summary", headers=owner["headers"]).status_code == 200
        assert client.get(f"/api/v1/businesses/{bid}/profitability/stores?start_date=2026-10-04&end_date=2026-10-06&compare=previous_equivalent", headers=owner["headers"]).status_code == 200
        assert client.get(f"/api/v1/businesses/{bid}/profitability/products", headers=owner["headers"]).status_code == 200
        assert client.get(f"/api/v1/businesses/{bid}/profitability/categories", headers=owner["headers"]).status_code == 200
        assert client.get(f"/api/v1/businesses/{bid}/profitability/trends", headers=owner["headers"]).status_code == 200

        # Cross-tenant rejected
        assert client.get(f"/api/v1/businesses/{bid}/profitability/summary", headers=other["headers"]).status_code == 403
