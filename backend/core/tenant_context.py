"""Authorized tenant context for a single request."""

from dataclasses import dataclass
from backend.core.permissions import Permission, Role, require_permission


@dataclass(frozen=True)
class TenantContext:
    user_id: str
    email: str
    business_id: str
    role: Role
    is_demo: bool = False

    def assert_permission(self, permission: Permission) -> None:
        require_permission(self.role.value, permission)
