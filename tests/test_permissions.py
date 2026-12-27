"""Tests for Role-Based Access Control (OWNER, ADMIN, ANALYST, VIEWER)."""

from tests.saas_test_helpers import make_test_client, register_and_login


def test_rbac_role_permissions_enforced_on_backend(tmp_path):
    with make_test_client(tmp_path) as client:
        owner = register_and_login(client, "owner@co.com", "Owner")
        admin = register_and_login(client, "admin@co.com", "Admin")
        analyst = register_and_login(client, "analyst@co.com", "Analyst")
        viewer = register_and_login(client, "viewer@co.com", "Viewer")

        biz = client.post("/api/v1/businesses", headers=owner["headers"], json={"business_name": "RetailCo"}).json()
        bid = biz["business_id"]

        assert client.post(f"/api/v1/businesses/{bid}/members", headers=owner["headers"], json={"email": "admin@co.com", "role": "ADMIN"}).status_code == 201
        assert client.post(f"/api/v1/businesses/{bid}/members", headers=owner["headers"], json={"email": "analyst@co.com", "role": "ANALYST"}).status_code == 201
        assert client.post(f"/api/v1/businesses/{bid}/members", headers=owner["headers"], json={"email": "viewer@co.com", "role": "VIEWER"}).status_code == 201

        csv_bytes = b"transaction_id,store_id,transaction_timestamp,gross_amount,net_amount\nT1,S1,2026-10-01T10:00:00Z,100,90\n"

        # VIEWER cannot upload or invite or update business
        assert client.get(f"/api/v1/businesses/{bid}/analytics/summary", headers=viewer["headers"]).status_code == 200
        assert client.post(
            f"/api/v1/businesses/{bid}/imports", headers=viewer["headers"],
            data={"dataset_type": "sales_transactions"}, files={"file": ("s.csv", csv_bytes, "text/csv")},
        ).status_code == 403
        assert client.patch(f"/api/v1/businesses/{bid}", headers=viewer["headers"], json={"business_name": "XX"}).status_code == 403

        # ANALYST can upload, cannot invite members or update business
        assert client.post(
            f"/api/v1/businesses/{bid}/imports", headers=analyst["headers"],
            data={"dataset_type": "sales_transactions"}, files={"file": ("s.csv", csv_bytes, "text/csv")},
        ).status_code == 201
        assert client.post(f"/api/v1/businesses/{bid}/members", headers=analyst["headers"], json={"email": "x@co.com", "role": "VIEWER"}).status_code == 403

        # ADMIN cannot modify business settings (OWNER-only MANAGE_BUSINESS), can list members
        assert client.get(f"/api/v1/businesses/{bid}/members", headers=admin["headers"]).status_code == 200
        assert client.patch(f"/api/v1/businesses/{bid}", headers=admin["headers"], json={"business_name": "XX"}).status_code == 403
