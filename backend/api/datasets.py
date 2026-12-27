"""Tenant dataset metadata & analytics adapter endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.analytics.existing_engine_adapter import ExistingEngineAdapter
from backend.api.dependencies import get_tenant_context
from backend.core.permissions import Permission
from backend.core.tenant_context import TenantContext
from backend.database.connection import get_db
from backend.database.repositories import TenantRepository

router = APIRouter(prefix="/businesses/{business_id}", tags=["Datasets & Analytics"])


@router.get("/datasets")
def list_datasets(ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    ctx.assert_permission(Permission.VIEW_ANALYTICS)
    rows = TenantRepository.list_datasets(db, ctx.business_id)
    return [
        {
            "dataset_id": d.dataset_id,
            "import_id": d.import_id,
            "dataset_type": d.dataset_type,
            "row_count": d.row_count,
            "schema_version": d.schema_version,
            "created_at": d.created_at,
        }
        for d in rows
    ]


@router.get("/analytics/summary")
def get_tenant_analytics_summary(ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    return ExistingEngineAdapter.get_profit_summary(db, ctx)
