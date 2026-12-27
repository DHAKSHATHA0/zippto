"""Phase 11.1 Security Audit, Penetration, Auth, Storage, and Transaction Tests."""

import json
from backend.core.security import hash_password, login_rate_limiter, verify_password
from backend.database import connection as db_conn
from backend.database.models import User
from tests.saas_test_helpers import make_test_client, register_and_login


def test_argon2id_hashing_and_jwt_tampering(tmp_path):
    h = hash_password("Secret#2026")
    assert h.startswith("$argon2id$")
    assert verify_password("Secret#2026", h) is True
    assert verify_password("WrongPass", h) is False

    with make_test_client(tmp_path) as client:
        auth = register_and_login(client, "sec@co.com", "Sec User")
        tok = auth["token"]
        # Tamper with JWT payload/signature
        parts = tok.split(".")
        tampered = f"{parts[0]}.{parts[1]}x.{parts[2]}"
        assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tampered}"}).status_code == 401
        assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not.a.jwt"}).status_code == 401


def test_login_rate_limiting_enforced(tmp_path):
    login_rate_limiter._attempts.clear()
    with make_test_client(tmp_path) as client:
        register_and_login(client, "rl@co.com", "RL User")
        login_rate_limiter._attempts.clear()
        for _ in range(10):
            r = client.post("/api/v1/auth/login", json={"email": "rl@co.com", "password": "wrong"})
            assert r.status_code == 401
        # 11th attempt within window triggers 429
        r_blocked = client.post("/api/v1/auth/login", json={"email": "rl@co.com", "password": "wrong"})
        assert r_blocked.status_code == 429
    login_rate_limiter._attempts.clear()


def test_cross_tenant_penetration_and_membership_revocation(tmp_path):
    with make_test_client(tmp_path) as client:
        owner_a = register_and_login(client, "oa@co.com", "Owner A")
        user_b = register_and_login(client, "ub@co.com", "User B")

        biz_a = client.post("/api/v1/businesses", headers=owner_a["headers"], json={"business_name": "Tenant A"}).json()
        bid_a = biz_a["business_id"]

        # Invite User B as ANALYST, then remove User B -> access immediately revoked
        assert client.post(
            f"/api/v1/businesses/{bid_a}/members",
            headers=owner_a["headers"],
            json={"email": "ub@co.com", "role": "ANALYST"},
        ).status_code == 201
        assert client.get(f"/api/v1/businesses/{bid_a}", headers=user_b["headers"]).status_code == 200

        assert client.delete(
            f"/api/v1/businesses/{bid_a}/members/{user_b['user']['user_id']}",
            headers=owner_a["headers"],
        ).status_code == 200
        assert client.get(f"/api/v1/businesses/{bid_a}", headers=user_b["headers"]).status_code == 403

        # Business ID substitution & non-existent UUID -> 403
        assert client.get("/api/v1/businesses/00000000-0000-0000-0000-000000000000/datasets", headers=user_b["headers"]).status_code == 403

        # No absolute server path exposed in import response
        csv_bytes = b"transaction_id,store_id,transaction_timestamp,gross_amount,net_amount\nT1,S1,2026-10-01T10:00:00Z,100,90\n"
        imp = client.post(
            f"/api/v1/businesses/{bid_a}/imports",
            headers=owner_a["headers"],
            data={"dataset_type": "sales_transactions"},
            files={"file": ("../../evil.py.csv", csv_bytes, "text/csv")},
        )
        assert imp.status_code == 201
        body_text = json.dumps(imp.json())
        assert str(tmp_path) not in body_text
        assert "stored_rel_path" not in imp.json()

        # Non-CSV executable upload rejected
        bad_ext = client.post(
            f"/api/v1/businesses/{bid_a}/imports",
            headers=owner_a["headers"],
            data={"dataset_type": "sales_transactions"},
            files={"file": ("payload.py", b"print('pwned')", "text/plain")},
        )
        assert bad_ext.status_code == 422


def test_transaction_rollback_leaves_no_partial_state(tmp_path):
    with make_test_client(tmp_path) as client:
        db = next(db_conn.get_db())
        try:
            u = User(email="rollback@co.com", full_name="RB", password_hash=hash_password("Pass#1234"))
            db.add(u)
            db.flush()
            db.rollback()
            assert db.query(User).filter(User.email == "rollback@co.com").first() is None
        finally:
            db.close()
