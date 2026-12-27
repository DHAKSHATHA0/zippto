"""Protected Demand Intelligence endpoints under /api/v1/businesses/{business_id}/demand."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
import pandas as pd
from sqlalchemy.orm import Session

from backend.api.dependencies import get_tenant_context
from backend.core.permissions import Permission
from backend.core.tenant_context import TenantContext
from backend.database.connection import get_db
from backend.database.repositories import TenantRepository
from backend.services.storage_service import StorageService
from src.demand_intelligence.forecaster import generate_tenant_demand_forecast
from src.demand_intelligence.readiness import assess_demand_readiness
from src.profit_intelligence.data_adapter import load_tenant_financial_frames

router = APIRouter(prefix="/businesses/{business_id}/demand", tags=["Demand Intelligence"])


def _load_inventory_frame(db: Session, ctx: TenantContext) -> pd.DataFrame:
    datasets = TenantRepository.list_datasets(db, ctx.business_id)
    inv_ds = [d for d in datasets if d.dataset_type == "inventory"]
    if not inv_ds:
        return pd.DataFrame()
    path = StorageService().resolve_tenant_file(ctx.business_id, inv_ds[0].stored_rel_path)
    return pd.read_csv(path)


@router.get("/readiness")
def demand_readiness(
    store_id: Optional[str] = Query(default=None),
    product_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    ctx.assert_permission(Permission.VIEW_ANALYTICS)
    tx, _, _, currency, tz = load_tenant_financial_frames(db, ctx, store_id=store_id, category=category)
    if product_id and not tx.empty and "product_id" in tx.columns:
        tx = tx[tx["product_id"] == product_id]
    inv = _load_inventory_frame(db, ctx) if not ctx.is_demo else pd.DataFrame()
    return {
        "business_id": ctx.business_id,
        "readiness": assess_demand_readiness(tx, inv, currency, tz),
    }


@router.get("/forecast")
def demand_forecast(
    horizon_days: int = Query(default=14, ge=1, le=60),
    store_id: Optional[str] = Query(default=None),
    product_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    ctx.assert_permission(Permission.VIEW_ANALYTICS)
    tx, _, _, currency, tz = load_tenant_financial_frames(db, ctx)
    inv = _load_inventory_frame(db, ctx) if not ctx.is_demo else pd.DataFrame()
    res = generate_tenant_demand_forecast(
        tx, inv, horizon_days=horizon_days, store_id=store_id,
        product_id=product_id, category=category,
        expected_currency=currency, expected_timezone=tz,
    )
    return {"business_id": ctx.business_id, **res}


@router.get("/forecast/accuracy")
def demand_forecast_accuracy(
    store_id: Optional[str] = Query(default=None),
    product_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    ctx.assert_permission(Permission.VIEW_ANALYTICS)
    tx, _, _, currency, tz = load_tenant_financial_frames(db, ctx)
    inv = _load_inventory_frame(db, ctx) if not ctx.is_demo else pd.DataFrame()
    res = generate_tenant_demand_forecast(
        tx, inv, horizon_days=14, store_id=store_id,
        product_id=product_id, category=category,
        expected_currency=currency, expected_timezone=tz,
    )
    return {
        "business_id": ctx.business_id,
        "status": res["status"],
        "model_used": res["model_used"],
        "evaluation": res["evaluation"],
        "readiness": res["readiness"],
    }
