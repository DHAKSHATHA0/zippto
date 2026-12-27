"""Tests for UUID-isolated storage and path traversal prevention."""

import uuid
import pytest

from backend.core.exceptions import TenantIsolationError
from backend.services.storage_service import StorageService


def test_storage_isolation_and_path_traversal_blocked(tmp_path):
    storage = StorageService(storage_root=tmp_path)
    bid_a = str(uuid.uuid4())
    bid_b = str(uuid.uuid4())

    rel_a, _, _ = storage.save_csv_bytes(bid_a, b"col1,col2\n1,2\n")
    # Stored filename is UUID, never user filename
    assert rel_a.startswith(f"{bid_a}/")
    assert rel_a.endswith(".csv")

    # Cross-tenant resolution blocked
    with pytest.raises(TenantIsolationError):
        storage.resolve_tenant_file(bid_b, rel_a)

    # Path traversal blocked
    with pytest.raises(TenantIsolationError):
        storage.resolve_tenant_file(bid_a, "../etc/passwd")
    with pytest.raises(TenantIsolationError):
        storage.resolve_tenant_file(bid_a, f"{bid_a}/../../other.csv")
