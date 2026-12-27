"""Batch D tests: Onboarding, Store limits, CSV inspection, Data Quality, Subscriptions, Observability, and Product Telemetry."""

from tests.saas_test_helpers import make_test_client, register_and_login


def test_commercial_pilot_end_to_end(tmp_path):
    with make_test_client(tmp_path) as client:
        # 1. Health, readiness, metrics & Request-ID
        h = client.get("/api/v1/health")
        assert h.status_code == 200
        assert "X-Request-ID" in h.headers

        r = client.get("/api/v1/health/ready")
        assert r.status_code == 200
        assert r.json()["database"] == "connected"
        assert r.json()["storage"] == "available"

        # 2. Register user & create business
        owner = register_and_login(client, "pilot_owner@freshmart.com", "Pilot Owner")
        biz = client.post(
            "/api/v1/businesses",
            headers=owner["headers"],
            json={"business_name": "FreshMart Pilot", "business_type": "Supermarket", "currency": "INR", "timezone": "Asia/Kolkata"},
        )
        assert biz.status_code == 201
        bid = biz.json()["business_id"]

        # 3. Onboarding status before stores/data
        ob0 = client.get(f"/api/v1/businesses/{bid}/onboarding/status", headers=owner["headers"])
        assert ob0.status_code == 200
        assert ob0.json()["onboarding_complete"] is False

        # 4. Subscription plans & custom limit enforcement on stores
        plans = client.get("/api/v1/plans", headers=owner["headers"])
        assert plans.status_code == 200
        assert {p["plan_code"] for p in plans.json()} >= {"STARTER", "GROWTH", "ENTERPRISE"}

        upd = client.put(
            f"/api/v1/businesses/{bid}/subscription",
            headers=owner["headers"],
            json={"plan_code": "STARTER", "status": "TRIAL", "custom_limits_override": {"max_stores": 1, "max_monthly_imported_rows": 5}},
        )
        assert upd.status_code == 200

        s1 = client.post(
            f"/api/v1/businesses/{bid}/stores",
            headers=owner["headers"],
            json={"store_name": "Koramangala Store", "city": "Bengaluru", "store_type": "supermarket"},
        )
        assert s1.status_code == 201

        s2 = client.post(
            f"/api/v1/businesses/{bid}/stores",
            headers=owner["headers"],
            json={"store_name": "Indiranagar Store", "city": "Bengaluru"},
        )
        assert s2.status_code == 403  # Store limit = 1 enforced server-side

        # 5. CSV structure inspection & auto-mapping suggestion
        aliased_csv = (
            b"order_id,warehouse_id,order_timestamp,gmv,net_gmv\n"
            b"ORD-1,S-1,2026-10-01T10:00:00Z,500,450\n"
            b"ORD-2,S-1,2026-10-01T11:00:00Z,300,280\n"
        )
        insp = client.post(
            f"/api/v1/businesses/{bid}/imports/inspect",
            headers=owner["headers"],
            data={"dataset_type": "sales_transactions"},
            files={"file": ("orders.csv", aliased_csv, "text/csv")},
        )
        assert insp.status_code == 200
        insp_data = insp.json()
        assert insp_data["row_count"] == 2
        assert insp_data["suggested_mapping"]["order_id"] == "transaction_id"
        assert insp_data["missing_required_after_suggestion"] == []

        # Invalid file extension rejected
        bad_ext = client.post(
            f"/api/v1/businesses/{bid}/imports",
            headers=owner["headers"],
            data={"dataset_type": "sales_transactions"},
            files={"file": ("orders.txt", aliased_csv, "text/plain")},
        )
        assert bad_ext.status_code == 422

        # Import with suggested mapping
        import json
        imp_ok = client.post(
            f"/api/v1/businesses/{bid}/imports",
            headers=owner["headers"],
            data={"dataset_type": "sales_transactions", "mapping_config": json.dumps(insp_data["suggested_mapping"])},
            files={"file": ("orders.csv", aliased_csv, "text/csv")},
        )
        assert imp_ok.status_code == 201
        assert imp_ok.json()["status"] == "COMPLETED"
        assert imp_ok.json()["accepted_rows"] == 2

        # Duplicate checksum rejected with 409
        imp_dup = client.post(
            f"/api/v1/businesses/{bid}/imports",
            headers=owner["headers"],
            data={"dataset_type": "sales_transactions"},
            files={"file": ("orders.csv", aliased_csv, "text/csv")},
        )
        assert imp_dup.status_code == 409

        # Monthly row limit (5) exceeded on 4-row returns upload
        ret_csv = (
            b"return_id,transaction_id,return_amount,return_timestamp\n"
            b"R1,ORD-1,50,2026-10-02T10:00:00Z\n"
            b"R2,ORD-2,50,2026-10-02T10:00:00Z\n"
            b"R3,ORD-3,50,2026-10-02T10:00:00Z\n"
            b"R4,ORD-4,50,2026-10-02T10:00:00Z\n"
        )
        imp_limit = client.post(
            f"/api/v1/businesses/{bid}/imports",
            headers=owner["headers"],
            data={"dataset_type": "returns"},
            files={"file": ("returns.csv", ret_csv, "text/csv")},
        )
        assert imp_limit.status_code == 403

        # 6. Data Quality Center & Onboarding Completion
        dq = client.get(f"/api/v1/businesses/{bid}/data-quality", headers=owner["headers"])
        assert dq.status_code == 200
        dq_data = dq.json()
        assert dq_data["record_counts_by_type"]["sales_transactions"] == 2
        assert dq_data["feature_readiness"]["profitability"]["ready"] is True
        assert dq_data["feature_readiness"]["stockout_risk"]["ready"] is False

        ob1 = client.get(f"/api/v1/businesses/{bid}/onboarding/status", headers=owner["headers"])
        assert ob1.status_code == 200
        assert ob1.json()["onboarding_complete"] is True

        # 7. Usage & Product Telemetry + Metrics
        usage = client.get(f"/api/v1/businesses/{bid}/usage", headers=owner["headers"])
        assert usage.status_code == 200
        assert usage.json()["monthly_imported_rows"] == 2

        prod = client.get("/api/v1/analytics/product-usage", headers=owner["headers"])
        assert prod.status_code == 200
        assert prod.json()["completed_imports"] >= 1

        met = client.get("/api/v1/health/metrics")
        assert met.status_code == 200
        assert met.json()["metrics"]["total_requests"] > 0

        # 8. Unauthorized role cannot update subscription
        viewer = register_and_login(client, "viewer@freshmart.com", "Viewer User")
        client.post(
            f"/api/v1/businesses/{bid}/members",
            headers=owner["headers"],
            json={"email": "viewer@freshmart.com", "role": "VIEWER"},
        )
        forbidden_sub = client.put(
            f"/api/v1/businesses/{bid}/subscription",
            headers=viewer["headers"],
            json={"plan_code": "ENTERPRISE"},
        )
        assert forbidden_sub.status_code == 403
