"""Tests for user registration, login, logout, token expiration, and protected routes."""

from backend.core.security import create_access_token
from tests.saas_test_helpers import make_test_client, register_and_login


def test_registration_login_duplicate_and_invalid_password(tmp_path):
    with make_test_client(tmp_path) as client:
        auth = register_and_login(client, "alice@abc.com", "Alice")
        # Duplicate email rejected
        dup = client.post("/api/v1/auth/register", json={"email": "alice@abc.com", "full_name": "Alice2", "password": "StrongPass#123"})
        assert dup.status_code == 409

        # Invalid password rejected
        bad = client.post("/api/v1/auth/login", json={"email": "alice@abc.com", "password": "WrongPassword"})
        assert bad.status_code == 401

        # Protected /auth/me works with valid token
        me = client.get("/api/v1/auth/me", headers=auth["headers"])
        assert me.status_code == 200
        assert me.json()["email"] == "alice@abc.com"
        assert "password_hash" not in me.json()


def test_protected_endpoint_rejects_missing_expired_and_logged_out_tokens(tmp_path):
    with make_test_client(tmp_path) as client:
        assert client.get("/api/v1/auth/me").status_code == 401

        auth = register_and_login(client, "bob@fresh.com", "Bob")
        # Expired token rejected
        expired = create_access_token(auth["user"]["user_id"], "bob@fresh.com", expires_minutes=-5)
        assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired['access_token']}"}).status_code == 401

        # Logout revokes token
        assert client.post("/api/v1/auth/logout", headers=auth["headers"]).status_code == 200
        assert client.get("/api/v1/auth/me", headers=auth["headers"]).status_code == 401
