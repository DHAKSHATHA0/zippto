"""Tests for strict cross-tenant isolation across APIs, imports, and businesses."""

from tests.saas_test_helpers import make_test_client, register_and_login


def test_cross_tenant_access_strictly_rejected(tmp_path):
    with make_test_client(tmp_path) as client:
        user_a = register_and_login(client, "a@abc.com", "User A")
        user_b = register_and_login(client, "b@freshmart.com", "User B")

        biz_a = client.post("/api/v1/businesses", headers=user_a["headers"], json={"business_name": "ABC Grocery"}).json()
        biz_b = client.post("/api/v1/businesses", headers=user_b["headers"], json={"business_name": "FreshMart", "business_type": "Supermarket"}).json()

        # User A uploads CSV to Business A
        csv_bytes = b"transaction_id,store_id,transaction_timestamp,gross_amount,net_amount\nT1,S1,2026-10-01T10:00:00Z,100,90\n"
        imp_a = client.post(
            f"/api/v1/businesses/{biz_a['business_id']}/imports",
            headers=user_a["headers"],
            data={"dataset_type": "sales_transactions"},
            files={"file": ("sales.csv", csv_bytes, "text/csv")},
        )
        assert imp_a.status_code == 201
        imp_id = imp_a.json()["import_id"]

        # User B attempts to read/modify/preview Business A
        assert client.get(f"/api/v1/businesses/{biz_a['business_id']}", headers=user_b["headers"]).status_code == 403
        assert client.patch(f"/api/v1/businesses/{biz_a['business_id']}", headers=user_b["headers"], json={"business_name": "Hacked"}).status_code == 403
        assert client.get(f"/api/v1/businesses/{biz_a['business_id']}/imports", headers=user_b["headers"]).status_code == 403
        assert client.get(f"/api/v1/businesses/{biz_a['business_id']}/imports/{imp_id}/preview", headers=user_b["headers"]).status_code == 403
        assert client.get(f"/api/v1/businesses/{biz_a['business_id']}/analytics/summary", headers=user_b["headers"]).status_code == 403

        # User B only sees Business B in their workspace list
        b_list = client.get("/api/v1/businesses", headers=user_b["headers"]).json()
        assert [b["business_id"] for b in b_list] == [biz_b["business_id"]]
