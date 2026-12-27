"""Role-Based Access Control (RBAC) permission matrix."""

from enum import Enum
from typing import Dict, Set

from backend.core.exceptions import AuthorizationError


class Role(str, Enum):
    OWNER = "OWNER"
    ADMIN = "ADMIN"
    ANALYST = "ANALYST"
    VIEWER = "VIEWER"


class Permission(str, Enum):
    VIEW_ANALYTICS = "VIEW_ANALYTICS"
    RUN_ANALYTICS = "RUN_ANALYTICS"
    UPLOAD_DATASET = "UPLOAD_DATASET"
    MANAGE_OPERATIONS = "MANAGE_OPERATIONS"
    MANAGE_MEMBERS = "MANAGE_MEMBERS"
    MANAGE_BUSINESS = "MANAGE_BUSINESS"
    VIEW_RECOMMENDATIONS = "VIEW_RECOMMENDATIONS"
    GENERATE_RECOMMENDATIONS = "GENERATE_RECOMMENDATIONS"
    REVIEW_RECOMMENDATIONS = "REVIEW_RECOMMENDATIONS"


ROLE_PERMISSIONS: Dict[Role, Set[Permission]] = {
    Role.OWNER: {
        Permission.VIEW_ANALYTICS,
        Permission.RUN_ANALYTICS,
        Permission.UPLOAD_DATASET,
        Permission.MANAGE_OPERATIONS,
        Permission.MANAGE_MEMBERS,
        Permission.MANAGE_BUSINESS,
        Permission.VIEW_RECOMMENDATIONS,
        Permission.GENERATE_RECOMMENDATIONS,
        Permission.REVIEW_RECOMMENDATIONS,
    },
    Role.ADMIN: {
        Permission.VIEW_ANALYTICS,
        Permission.RUN_ANALYTICS,
        Permission.UPLOAD_DATASET,
        Permission.MANAGE_OPERATIONS,
        Permission.MANAGE_MEMBERS,
        Permission.VIEW_RECOMMENDATIONS,
        Permission.GENERATE_RECOMMENDATIONS,
        Permission.REVIEW_RECOMMENDATIONS,
    },
    Role.ANALYST: {
        Permission.VIEW_ANALYTICS,
        Permission.RUN_ANALYTICS,
        Permission.UPLOAD_DATASET,
        Permission.VIEW_RECOMMENDATIONS,
        Permission.GENERATE_RECOMMENDATIONS,
    },
    Role.VIEWER: {
        Permission.VIEW_ANALYTICS,
        Permission.VIEW_RECOMMENDATIONS,
    },
}


def require_permission(role_str: str, permission: Permission) -> None:
    """Verify that the user's business role grants `permission`."""
    try:
        role = Role(role_str)
    except ValueError as exc:
        raise AuthorizationError(f"Unknown role: {role_str}") from exc
    if permission not in ROLE_PERMISSIONS[role]:
        raise AuthorizationError(f"Role '{role.value}' lacks required permission '{permission.value}'.")
