"""Isolated FastAPI TestClient helper for Phase 11 SaaS tests."""

import os
from pathlib import Path
from fastapi.testclient import TestClient

from backend.core.config import get_settings
from backend.database import connection as db_conn
from backend.main import create_app


def make_test_client(tmp_path: Path) -> TestClient:
    """Create a fresh isolated SQLite DB + storage root + FastAPI TestClient."""
    db_file = tmp_path / "test_saas.db"
    storage_dir = tmp_path / "tenant_data"
    os.environ["APP_ENV"] = "test"
    os.environ["DATABASE_URL"] = f"sqlite:///{db_file.as_posix()}"
    os.environ["STORAGE_ROOT"] = str(storage_dir)
    os.environ["AUTH_SECRET_KEY"] = "test-secret-key-at-least-32-chars-long"
    os.environ["MAX_UPLOAD_MB"] = "1"

    get_settings.cache_clear()
    db_conn._engine = None
    db_conn._SessionLocal = None
    db_conn.init_db(os.environ["DATABASE_URL"])

    app = create_app()
    return TestClient(app)


def register_and_login(client: TestClient, email: str, full_name: str, password: str = "StrongPass#123") -> dict:
    r_reg = client.post("/api/v1/auth/register", json={"email": email, "full_name": full_name, "password": password})
    assert r_reg.status_code == 201, r_reg.text
    r_log = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r_log.status_code == 200, r_log.text
    data = r_log.json()
    return {
        "user": data["user"],
        "token": data["access_token"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }
