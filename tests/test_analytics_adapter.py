"""Tests for ExistingEngineAdapter: Demo Zippto vs isolated new retail tenant."""

from backend.analytics.existing_engine_adapter import ExistingEngineAdapter
from backend.core.permissions import Role
from backend.core.tenant_context import TenantContext
from backend.database import connection as db_conn
from backend.services.tenant_service import ensure_demo_workspace
from tests.saas_test_helpers import make_test_client, register_and_login


def test_demo_tenant_reproduces_audited_metrics_and_new_tenant_is_isolated(tmp_path):
    with make_test_client(tmp_path) as client:
        # 1. Verify demo tenant reproduces Phase 3/4 audited metrics
        db = next(db_conn.get_db())
        try:
            demo_biz = ensure_demo_workspace(db)
            demo_ctx = TenantContext(
                user_id="demo", email="demo@zippto.ai",
                business_id=demo_biz.business_id, role=Role.OWNER, is_demo=True,
            )
            demo_summary = ExistingEngineAdapter.get_profit_summary(db, demo_ctx)
            assert demo_summary["is_demo"] is True
            assert demo_summary["summary"]["total_delivered_orders"] == 316981
            assert abs(demo_summary["summary"]["net_gmv"] - 95121024.41) < 1.0
        finally:
            db.close()

        # 2. Verify new Supermarket tenant uses ONLY its own data & capability profile
        owner = register_and_login(client, "super@mart.com", "SuperMart Owner")
        biz = client.post(
            "/api/v1/businesses",
            headers=owner["headers"],
            json={"business_name": "FreshMart", "business_type": "Supermarket", "currency": "USD", "timezone": "America/New_York"},
        ).json()
        bid = biz["business_id"]

        # Before upload: 0 orders (never leaks Zippto demo data!)
        s0 = client.get(f"/api/v1/businesses/{bid}/analytics/summary", headers=owner["headers"]).json()
        assert s0["is_demo"] is False
        assert s0["summary"]["total_orders"] == 0
        assert s0["currency"] == "USD"

        # Upload Supermarket sales + operating costs
        sales_csv = (
            b"transaction_id,store_id,transaction_timestamp,gross_amount,net_amount\n"
            b"T1,SM1,2026-10-01T10:00:00Z,1000,1000\n"
            b"T2,SM1,2026-10-01T11:00:00Z,500,500\n"
        )
        costs_csv = b"cost_category,amount,effective_date\nstaffing,200,2026-10-01\n"
        assert client.post(
            f"/api/v1/businesses/{bid}/imports", headers=owner["headers"],
            data={"dataset_type": "sales_transactions"}, files={"file": ("sales.csv", sales_csv, "text/csv")},
        ).status_code == 201
        assert client.post(
            f"/api/v1/businesses/{bid}/imports", headers=owner["headers"],
            data={"dataset_type": "operating_costs"}, files={"file": ("costs.csv", costs_csv, "text/csv")},
        ).status_code == 201

        s1 = client.get(f"/api/v1/businesses/{bid}/analytics/summary", headers=owner["headers"]).json()
        assert s1["summary"]["total_orders"] == 2
        assert s1["summary"]["net_revenue"] == 1500.0
        # Supermarket default gross_margin_rate = 0.25 -> 1500 * 0.25 = 375.0 - 200.0 = 175.0
        assert s1["summary"]["gross_profit"] == 375.0
        assert s1["summary"]["operating_costs"] == 200.0
        assert s1["summary"]["contribution_margin"] == 175.0
