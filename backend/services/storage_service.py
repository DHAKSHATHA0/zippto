"""Tenant-isolated local file storage abstraction (path-traversal safe)."""

import hashlib
import uuid
from pathlib import Path
from typing import Tuple

from backend.core.config import get_settings
from backend.core.exceptions import TenantIsolationError, ValidationError


class StorageService:
    """Stores tenant files strictly under UUID-scoped directories with safe UUID filenames."""

    def __init__(self, storage_root: Path = None):
        self.root = (storage_root or get_settings().storage_root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _validate_uuid_segment(self, value: str, label: str) -> str:
        try:
            parsed = uuid.UUID(str(value))
            return str(parsed)
        except ValueError as exc:
            raise ValidationError(f"Invalid {label} UUID.") from exc

    def get_tenant_dir(self, business_id: str) -> Path:
        safe_bid = self._validate_uuid_segment(business_id, "business_id")
        tenant_dir = (self.root / safe_bid).resolve()
        if not tenant_dir.is_relative_to(self.root):
            raise TenantIsolationError("Invalid tenant storage path.")
        tenant_dir.mkdir(parents=True, exist_ok=True)
        return tenant_dir

    def save_csv_bytes(self, business_id: str, content: bytes) -> Tuple[str, str, int]:
        """
        Save uploaded CSV bytes under a server-generated UUID filename.
        Returns (relative_storage_key, sha256_checksum, size_bytes).
        Never uses user-supplied filename in the filesystem path.
        """
        max_bytes = get_settings().max_upload_bytes
        size_bytes = len(content)
        if size_bytes == 0:
            raise ValidationError("Uploaded file is empty.")
        if size_bytes > max_bytes:
            raise ValidationError(f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.")

        checksum = hashlib.sha256(content).hexdigest()
        tenant_dir = self.get_tenant_dir(business_id)
        safe_name = f"{uuid.uuid4()}.csv"
        dest = (tenant_dir / safe_name).resolve()
        if not dest.is_relative_to(tenant_dir):
            raise TenantIsolationError("Path traversal attempt blocked.")

        dest.write_bytes(content)
        rel_key = f"{tenant_dir.name}/{safe_name}"
        return rel_key, checksum, size_bytes

    def resolve_tenant_file(self, business_id: str, stored_rel_path: str) -> Path:
        """
        Resolve a stored relative key and verify it belongs strictly to `business_id`.
        Blocks path traversal and cross-tenant file access.
        """
        if ".." in stored_rel_path or Path(stored_rel_path).is_absolute():
            raise TenantIsolationError("Path traversal attempt blocked.")
        tenant_dir = self.get_tenant_dir(business_id)
        target = (self.root / stored_rel_path).resolve()
        if not target.is_relative_to(tenant_dir):
            raise TenantIsolationError("Cross-tenant file access forbidden.")
        return target
