"""Data Quality Center & Operational Product Usage endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user, get_tenant_context
from backend.core.permissions import Permission
from backend.core.tenant_context import TenantContext
from backend.database.connection import get_db
from backend.database.models import User
from backend.services.data_quality_service import DataQualityService
from backend.services.product_analytics_service import ProductAnalyticsService

router = APIRouter(tags=["Data Quality & Product Analytics"])


@router.get("/businesses/{business_id}/data-quality")
def get_data_quality(ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    ctx.assert_permission(Permission.VIEW_ANALYTICS)
    return DataQualityService.assess_business(db, ctx.business_id, is_demo=ctx.is_demo)


@router.get("/businesses/{business_id}/product-usage")
def get_tenant_product_usage(ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    ctx.assert_permission(Permission.VIEW_ANALYTICS)
    return ProductAnalyticsService.get_platform_summary(db, business_id=ctx.business_id)


@router.get("/analytics/product-usage")
def get_platform_product_usage(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Tenant-safe aggregated operational telemetry across the platform (no tenant financial PII)."""
    return ProductAnalyticsService.get_platform_summary(db, business_id=None)
