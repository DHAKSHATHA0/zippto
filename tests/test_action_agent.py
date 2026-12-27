"""FastTrack Batch C AI Action Agent & Profit-to-Action Workflow tests."""

from tests.saas_test_helpers import make_test_client, register_and_login


def test_action_agent_end_to_end_idempotency_simulation_rbac_and_audit(tmp_path):
    with make_test_client(tmp_path) as client:
        owner = register_and_login(client, "act_own@co.com", "Owner")
        analyst = register_and_login(client, "act_ana@co.com", "Analyst")
        viewer = register_and_login(client, "act_view@co.com", "Viewer")
        other = register_and_login(client, "act_oth@co.com", "Other")

        bid = client.post("/api/v1/businesses", headers=owner["headers"], json={"business_name": "ActionMart", "business_type": "Supermarket"}).json()["business_id"]
        assert client.post(f"/api/v1/businesses/{bid}/members", headers=owner["headers"], json={"email": "act_ana@co.com", "role": "ANALYST"}).status_code == 201
        assert client.post(f"/api/v1/businesses/{bid}/members", headers=owner["headers"], json={"email": "act_view@co.com", "role": "VIEWER"}).status_code == 201

        # 1. Missing data -> 0 recommendations invented
        r_empty = client.post(f"/api/v1/businesses/{bid}/actions/generate", headers=owner["headers"])
        assert r_empty.status_code == 201
        assert r_empty.json()["created_count"] == 0

        # 2. Upload sales (heavy discount + negative GP) & inventory (stockout + excess)
        sales_csv = (
            b"transaction_id,store_id,product_id,product_name,category,transaction_timestamp,quantity,gross_amount,discount_amount,net_amount,unit_cost\n"
            b"T1,S1,P_DISC,Discounted Milk,Dairy,2026-10-01T10:00:00Z,5,100,40,60,20\n"
            b"T2,S1,P_EXC,Slow Tea,Beverages,2026-10-01T10:00:00Z,1,20,0,20,5\n"
        )
        inv_csv = (
            b"store_id,product_id,available_quantity,supplier_lead_time_days,snapshot_timestamp\n"
            b"S1,P_DISC,2,5,2026-10-02T10:00:00Z\n"
            b"S1,P_EXC,500,3,2026-10-02T10:00:00Z\n"
        )
        assert client.post(f"/api/v1/businesses/{bid}/imports", headers=owner["headers"], data={"dataset_type": "sales_transactions"}, files={"file": ("s.csv", sales_csv, "text/csv")}).status_code == 201
        assert client.post(f"/api/v1/businesses/{bid}/imports", headers=owner["headers"], data={"dataset_type": "inventory"}, files={"file": ("i.csv", inv_csv, "text/csv")}).status_code == 201

        # VIEWER cannot generate (403)
        assert client.post(f"/api/v1/businesses/{bid}/actions/generate", headers=viewer["headers"]).status_code == 403

        # ANALYST generates recommendations
        r_gen = client.post(f"/api/v1/businesses/{bid}/actions/generate", headers=analyst["headers"])
        assert r_gen.status_code == 201
        assert r_gen.json()["created_count"] >= 3

        # Idempotency: second generate creates 0 duplicates
        r_gen2 = client.post(f"/api/v1/businesses/{bid}/actions/generate", headers=analyst["headers"])
        assert r_gen2.json()["created_count"] == 0

        # Pagination & filtering
        r_list = client.get(f"/api/v1/businesses/{bid}/actions/recommendations?status=PENDING_REVIEW&limit=2&offset=0", headers=viewer["headers"])
        assert r_list.status_code == 200
        assert len(r_list.json()["items"]) == 2
        rec_id = r_list.json()["items"][0]["recommendation_id"]

        # Simulate before approval
        r_sim = client.post(f"/api/v1/businesses/{bid}/actions/recommendations/{rec_id}/simulate", headers=analyst["headers"])
        assert r_sim.status_code == 200
        assert r_sim.json()["simulation_result"]["is_simulated"] is True

        # ANALYST cannot approve (403); OWNER approves (200)
        assert client.post(f"/api/v1/businesses/{bid}/actions/recommendations/{rec_id}/approve", headers=analyst["headers"], json={"comment": "Try"}).status_code == 403
        r_app = client.post(f"/api/v1/businesses/{bid}/actions/recommendations/{rec_id}/approve", headers=owner["headers"], json={"comment": "Approved for pilot"})
        assert r_app.status_code == 200
        assert r_app.json()["status"] == "APPROVED"

        # Invalid transition: APPROVED -> REJECTED blocked (422)
        assert client.post(f"/api/v1/businesses/{bid}/actions/recommendations/{rec_id}/reject", headers=owner["headers"], json={"rejection_reason": "Too late"}).status_code == 422

        # Valid transitions: APPROVED -> IN_PROGRESS -> COMPLETED
        assert client.patch(f"/api/v1/businesses/{bid}/actions/recommendations/{rec_id}/status", headers=owner["headers"], json={"status": "IN_PROGRESS"}).status_code == 200
        assert client.patch(f"/api/v1/businesses/{bid}/actions/recommendations/{rec_id}/status", headers=owner["headers"], json={"status": "COMPLETED"}).status_code == 200

        # Audit trail integrity
        hist = client.get(f"/api/v1/businesses/{bid}/actions/recommendations/{rec_id}/history", headers=viewer["headers"]).json()["history"]
        actions = [h["action"] for h in hist]
        assert "RECOMMENDATION_CREATED" in actions
        assert "SIMULATION_EXECUTED" in actions
        assert "APPROVED" in actions
        assert "STATUS_CHANGED_TO_COMPLETED" in actions

        # Rejection on second recommendation
        rec2_id = r_list.json()["items"][1]["recommendation_id"]
        r_rej = client.post(f"/api/v1/businesses/{bid}/actions/recommendations/{rec2_id}/reject", headers=owner["headers"], json={"rejection_reason": "Not aligned"})
        assert r_rej.status_code == 200
        assert r_rej.json()["status"] == "REJECTED"

        # Summary endpoint
        assert client.get(f"/api/v1/businesses/{bid}/actions/summary", headers=viewer["headers"]).status_code == 200

        # Cross-tenant & unauthenticated blocked
        assert client.get(f"/api/v1/businesses/{bid}/actions/recommendations", headers=other["headers"]).status_code == 403
        assert client.get(f"/api/v1/businesses/{bid}/actions/recommendations/{rec_id}/history", headers=other["headers"]).status_code == 403
        assert client.get(f"/api/v1/businesses/{bid}/actions/recommendations").status_code == 401
