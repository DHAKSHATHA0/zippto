"""Phase 12 Profit Leak Radar tests (demo, isolated tenant, RBAC, cross-tenant)."""

from backend.core.permissions import Role
from backend.core.tenant_context import TenantContext
from backend.database import connection as db_conn
from backend.profit_radar.leak_detector import ProfitLeakDetector
from backend.services.tenant_service import ensure_demo_workspace
from tests.saas_test_helpers import make_test_client, register_and_login


def test_profit_radar_demo_and_isolated_tenant(tmp_path):
    with make_test_client(tmp_path) as client:
        # 1. Demo workspace detects audited night leaks
        db = next(db_conn.get_db())
        try:
            demo_biz = ensure_demo_workspace(db)
            demo_ctx = TenantContext(
                user_id="demo", email="demo@zippto.ai",
                business_id=demo_biz.business_id, role=Role.OWNER, is_demo=True,
            )
            radar = ProfitLeakDetector.scan(db, demo_ctx)
            assert radar["is_demo"] is True
            assert abs(radar["total_detected_leak_inr"] - 714893.05) < 1.0
            leak_ids = {l["leak_id"] for l in radar["leaks"]}
            assert "CITY_NIGHT_HYDERABAD" in leak_ids
            assert "LATE_HOURS_02_04" in leak_ids
        finally:
            db.close()

        # 2. Isolated tenant detects its own heavy discounts & cost overrun
        owner = register_and_login(client, "radar@mart.com", "Radar Owner")
        other = register_and_login(client, "other@mart.com", "Other User")
        bid = client.post(
            "/api/v1/businesses", headers=owner["headers"],
            json={"business_name": "RadarMart", "business_type": "Supermarket"},
        ).json()["business_id"]

        sales_csv = (
            b"transaction_id,store_id,transaction_timestamp,gross_amount,net_amount\n"
            b"T1,S1,2026-10-01T10:00:00Z,1000,700\n"
        )
        costs_csv = b"cost_category,amount,effective_date\nrent,500,2026-10-01\n"
        assert client.post(
            f"/api/v1/businesses/{bid}/imports", headers=owner["headers"],
            data={"dataset_type": "sales_transactions"}, files={"file": ("s.csv", sales_csv, "text/csv")},
        ).status_code == 201
        assert client.post(
            f"/api/v1/businesses/{bid}/imports", headers=owner["headers"],
            data={"dataset_type": "operating_costs"}, files={"file": ("c.csv", costs_csv, "text/csv")},
        ).status_code == 201

        r = client.get(f"/api/v1/businesses/{bid}/profit-radar", headers=owner["headers"])
        assert r.status_code == 200
        data = r.json()
        assert data["is_demo"] is False
        ids = {l["leak_id"] for l in data["leaks"]}
        assert "HEAVY_DISCOUNTS" in ids
        assert "OPERATING_COST_OVERRUN" in ids

        # 3. Cross-tenant access blocked (403) & unauthenticated blocked (401)
        assert client.get(f"/api/v1/businesses/{bid}/profit-radar", headers=other["headers"]).status_code == 403
        assert client.get(f"/api/v1/businesses/{bid}/profit-radar").status_code == 401
