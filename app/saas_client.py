"""Helper connecting Streamlit SaaS UI pages to the backend database & services."""

from contextlib import contextmanager
from backend.core.permissions import Role
from backend.core.tenant_context import TenantContext
from backend.database.connection import get_db, init_db
from backend.database.repositories import TenantRepository
from backend.services.tenant_service import ensure_demo_workspace


@contextmanager
def saas_db_session():
    init_db()
    gen = get_db()
    db = next(gen)
    try:
        ensure_demo_workspace(db)
        yield db
    finally:
        gen.close()


def build_tenant_context(db, user_id: str, email: str, business_id: str) -> TenantContext:
    mem = TenantRepository.get_membership(db, user_id, business_id)
    biz = TenantRepository.get_business_scoped(db, business_id)
    if mem is None or biz is None:
        raise PermissionError("Unauthorized workspace access.")
    return TenantContext(
        user_id=user_id,
        email=email,
        business_id=biz.business_id,
        role=Role(mem.role),
        is_demo=biz.is_demo,
    )
