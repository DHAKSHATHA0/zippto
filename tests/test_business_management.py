"""Tests for multi-tenant business creation, listing, and configuration."""

from tests.saas_test_helpers import make_test_client, register_and_login


def test_create_list_and_update_business(tmp_path):
    with make_test_client(tmp_path) as client:
        auth = register_and_login(client, "owner@abcgrocery.com", "Owner A")
        res = client.post(
            "/api/v1/businesses",
            headers=auth["headers"],
            json={"business_name": "ABC Grocery", "business_type": "Grocery", "currency": "INR", "timezone": "Asia/Kolkata"},
        )
        assert res.status_code == 201
        biz = res.json()
        assert biz["business_name"] == "ABC Grocery"
        assert biz["role"] == "OWNER"
        assert biz["is_demo"] is False
        assert biz["capability_profile"]["has_delivery"] is True

        lst = client.get("/api/v1/businesses", headers=auth["headers"])
        assert lst.status_code == 200
        assert len(lst.json()) == 1

        upd = client.patch(
            f"/api/v1/businesses/{biz['business_id']}",
            headers=auth["headers"],
            json={"business_name": "ABC Grocery Main"},
        )
        assert upd.status_code == 200
        assert upd.json()["business_name"] == "ABC Grocery Main"
