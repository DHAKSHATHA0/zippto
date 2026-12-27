"""Batch E Staging Pilot Dry-Run & Source-Record Financial Reconciliation.

Uses explicitly labelled synthetic staging validation fixtures (not real customer data)
to verify end-to-end onboarding, multi-dataset ingestion, intelligence outputs, and
exact Decimal reconciliation against raw source CSV records.
"""

from decimal import Decimal
import json
import time

from tests.saas_test_helpers import make_test_client, register_and_login


def test_staging_pilot_onboarding_and_source_reconciliation(tmp_path):
    with make_test_client(tmp_path) as client:
        timings = {}

        # Stage 1: User registration & Business creation
        t0 = time.perf_counter()
        owner = register_and_login(client, "staging_owner@pilotretail.test", "Staging Pilot Owner")
        biz_resp = client.post(
            "/api/v1/businesses",
            headers=owner["headers"],
            json={
                "business_name": "Staging Supermarket Fixture",
                "business_type": "Supermarket",
                "currency": "INR",
                "timezone": "Asia/Kolkata",
            },
        )
        assert biz_resp.status_code == 201
        bid = biz_resp.json()["business_id"]
        timings["registration_and_business_ms"] = round((time.perf_counter() - t0) * 1000, 2)

        # Stage 2: Store setup & Team onboarding
        t1 = time.perf_counter()
        st_resp = client.post(
            f"/api/v1/businesses/{bid}/stores",
            headers=owner["headers"],
            json={"store_name": "MG Road Supermarket", "city": "Bengaluru", "store_type": "supermarket"},
        )
        assert st_resp.status_code == 201
        store_id = st_resp.json()["store_id"]

        analyst = register_and_login(client, "staging_analyst@pilotretail.test", "Staging Analyst")
        mem_resp = client.post(
            f"/api/v1/businesses/{bid}/members",
            headers=owner["headers"],
            json={"email": "staging_analyst@pilotretail.test", "role": "ANALYST"},
        )
        assert mem_resp.status_code == 201
        timings["store_and_team_ms"] = round((time.perf_counter() - t1) * 1000, 2)

        # Stage 3: Upload aliased Sales, Products, Inventory, Operating Costs & Returns
        t2 = time.perf_counter()
        # 20 days of sales so Demand Intelligence (min 14 rows) & Profitability are both ready
        sales_lines = ["order_id,warehouse_id,product_id,order_timestamp,quantity,gmv,discount_amount,net_gmv"]
        expected_gross = Decimal("0")
        expected_discount = Decimal("0")
        expected_net = Decimal("0")
        for day in range(1, 21):
            gross = Decimal("1000.00")
            disc = Decimal("100.00")
            net = Decimal("900.00")
            expected_gross += gross
            expected_discount += disc
            expected_net += net
            sales_lines.append(
                f"ORD-{day:03d},{store_id},SKU-1,2026-10-{day:02d}T11:00:00Z,2,{gross},{disc},{net}"
            )
        # Add a loss-making / high-discount SKU-2 transaction so Action Agent detects a genuine profit leak
        expected_gross += Decimal("500.00")
        expected_discount += Decimal("250.00")
        expected_net += Decimal("250.00")
        sales_lines.append(
            f"ORD-021,{store_id},SKU-2,2026-10-20T12:00:00Z,1,500.00,250.00,250.00"
        )
        sales_csv = "\n".join(sales_lines).encode("utf-8")

        insp = client.post(
            f"/api/v1/businesses/{bid}/imports/inspect",
            headers=analyst["headers"],
            data={"dataset_type": "sales_transactions"},
            files={"file": ("sales.csv", sales_csv, "text/csv")},
        )
        assert insp.status_code == 200
        mapping = insp.json()["suggested_mapping"]

        imp_sales = client.post(
            f"/api/v1/businesses/{bid}/imports",
            headers=analyst["headers"],
            data={"dataset_type": "sales_transactions", "mapping_config": json.dumps(mapping)},
            files={"file": ("sales.csv", sales_csv, "text/csv")},
        )
        assert imp_sales.status_code == 201

        products_csv = (
            b"product_id,product_name,category,unit_cost\n"
            b"SKU-1,Basmati Rice 5kg,Staples,300.00\n"
            b"SKU-2,Premium Olive Oil 1L,Oils,400.00\n"
        )
        assert client.post(
            f"/api/v1/businesses/{bid}/imports",
            headers=analyst["headers"],
            data={"dataset_type": "products"},
            files={"file": ("products.csv", products_csv, "text/csv")},
        ).status_code == 201

        inv_csv = (
            f"store_id,product_id,available_quantity,snapshot_timestamp\n"
            f"{store_id},SKU-1,4,2026-10-20T23:00:00Z\n"
        ).encode("utf-8")
        assert client.post(
            f"/api/v1/businesses/{bid}/imports",
            headers=analyst["headers"],
            data={"dataset_type": "inventory"},
            files={"file": ("inventory.csv", inv_csv, "text/csv")},
        ).status_code == 201

        costs_csv = b"cost_category,amount,effective_date\nrent,2500.00,2026-10-01T00:00:00Z\n"
        assert client.post(
            f"/api/v1/businesses/{bid}/imports",
            headers=analyst["headers"],
            data={"dataset_type": "operating_costs"},
            files={"file": ("costs.csv", costs_csv, "text/csv")},
        ).status_code == 201
        timings["dataset_ingestion_ms"] = round((time.perf_counter() - t2) * 1000, 2)

        # Stage 4: Data Quality & Readiness verification
        dq = client.get(f"/api/v1/businesses/{bid}/data-quality", headers=owner["headers"])
        assert dq.status_code == 200
        dq_json = dq.json()
        assert dq_json["quality_checks"]["missing_product_costs"] == 0
        assert dq_json["quality_checks"]["missing_store_mappings"] == 0
        for feat in ("profitability", "profit_leak_radar", "demand_intelligence", "stockout_risk", "ai_action_agent"):
            assert dq_json["feature_readiness"][feat]["ready"] is True

        # Stage 5: Intelligence & Source-Record Financial Reconciliation
        t3 = time.perf_counter()
        prof = client.get(f"/api/v1/businesses/{bid}/profitability/summary", headers=owner["headers"])
        assert prof.status_code == 200
        p_json = prof.json()["metrics"]
        # Reconcile directly against source CSV totals:
        # SKU-1: 20 * 2 * 300 = 12,000 COGS; SKU-2: 1 * 400 = 400 COGS -> 12,400 COGS
        # Net sales = 18,250 -> gross_profit = 5,850; operating_expenses = 2,500 -> op_profit = 3,350
        assert Decimal(str(p_json["gross_sales"])) == expected_gross
        assert Decimal(str(p_json["discounts"])) == expected_discount
        assert Decimal(str(p_json["net_sales"])) == expected_net
        assert Decimal(str(p_json["cogs"])) == Decimal("12400.00")
        assert Decimal(str(p_json["gross_profit"])) == Decimal("5850.00")
        assert Decimal(str(p_json["operating_expenses"])) == Decimal("2500.00")
        assert Decimal(str(p_json["operating_profit"])) == Decimal("3350.00")

        # Demand & Stockout intelligence
        dem = client.get(f"/api/v1/businesses/{bid}/demand/readiness", headers=owner["headers"])
        assert dem.status_code == 200
        stk = client.get(f"/api/v1/businesses/{bid}/inventory/stockout-risks", headers=owner["headers"])
        assert stk.status_code == 200

        # AI Action Agent generate + owner approve
        gen = client.post(f"/api/v1/businesses/{bid}/actions/generate", headers=analyst["headers"])
        assert gen.status_code == 201
        recs = client.get(f"/api/v1/businesses/{bid}/actions/recommendations", headers=owner["headers"]).json()["items"]
        assert len(recs) >= 1
        rec_id = recs[0]["recommendation_id"]
        app = client.post(
            f"/api/v1/businesses/{bid}/actions/recommendations/{rec_id}/approve",
            headers=owner["headers"],
            json={"comments": "Verified in staging pilot dry-run"},
        )
        assert app.status_code == 200
        assert app.json()["status"] == "APPROVED"
        timings["intelligence_and_actions_ms"] = round((time.perf_counter() - t3) * 1000, 2)
        assert all(v >= 0 for v in timings.values())
