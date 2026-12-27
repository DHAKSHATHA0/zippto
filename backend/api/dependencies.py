"""FastAPI authentication and tenant authorization dependencies."""

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.core.exceptions import AuthenticationError, TenantIsolationError
from backend.core.permissions import Role
from backend.core.security import decode_access_token
from backend.core.tenant_context import TenantContext
from backend.database.connection import get_db, set_db_tenant_context
from backend.database.models import User
from backend.database.repositories import TenantRepository

_bearer = HTTPBearer(auto_error=False)


def get_current_user_and_token(
    creds: HTTPAuthorizationCredentials = Depends(_bearer),
    db: Session = Depends(get_db),
) -> tuple:
    if creds is None or not creds.credentials:
        raise AuthenticationError("Missing Bearer authentication token.")
    payload = decode_access_token(creds.credentials)
    jti = payload.get("jti")
    if not jti or TenantRepository.is_token_revoked(db, jti):
        raise AuthenticationError("Token has been revoked. Please log in again.")

    user = TenantRepository.get_user_by_id(db, payload.get("sub"))
    if user is None or not user.is_active:
        raise AuthenticationError("User account not found or inactive.")
    set_db_tenant_context(db, user_id=user.user_id)
    return user, payload


def get_current_user(user_and_tok: tuple = Depends(get_current_user_and_token)) -> User:
    return user_and_tok[0]


def get_tenant_context(
    business_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TenantContext:
    """Resolve and enforce authorized membership for `business_id`."""
    set_db_tenant_context(db, business_id=business_id, user_id=user.user_id)
    membership = TenantRepository.get_membership(db, user.user_id, business_id)
    if membership is None:
        raise TenantIsolationError("You are not an authorized member of this business workspace.")

    biz = TenantRepository.get_business_scoped(db, business_id)
    if biz is None:
        raise TenantIsolationError("Business workspace not found.")

    return TenantContext(
        user_id=user.user_id,
        email=user.email,
        business_id=biz.business_id,
        role=Role(membership.role),
        is_demo=biz.is_demo,
    )
