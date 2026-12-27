"""Profit Leak Radar API router under /api/v1/businesses/{business_id}/profit-radar."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.api.dependencies import get_tenant_context
from backend.core.tenant_context import TenantContext
from backend.database.connection import get_db
from backend.profit_radar.leak_detector import ProfitLeakDetector

router = APIRouter(prefix="/businesses/{business_id}/profit-radar", tags=["Profit Leak Radar"])


@router.get("")
def scan_profit_leaks(ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    return ProfitLeakDetector.scan(db, ctx)
