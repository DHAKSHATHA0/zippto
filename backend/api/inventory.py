"""Unified protected Retail Inventory Intelligence endpoints under /api/v1/businesses/{business_id}/inventory."""

from decimal import Decimal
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
from src.profit_intelligence.data_adapter import load_tenant_financial_frames
from src.stockout_intelligence.inventory_intelligence import evaluate_inventory_intelligence

router = APIRouter(prefix="/businesses/{business_id}/inventory", tags=["Inventory Intelligence"])


def _run_unified_inventory(
    db: Session,
    ctx: TenantContext,
    store_id: Optional[str] = None,
    product_id: Optional[str] = None,
    category: Optional[str] = None,
    risk_level: Optional[str] = None,
    velocity_status: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    planning_horizon_days: int = 30,
    review_period_days: int = 7,
    carrying_cost_rate: float = 0.20,
    default_lead_time_days: Optional[float] = None,
):
    ctx.assert_permission(Permission.VIEW_ANALYTICS)
    tx, _, profile, currency, _ = load_tenant_financial_frames(
        db, ctx, start_date=start_date, end_date=end_date, store_id=store_id, category=category
    )
    datasets = TenantRepository.list_datasets(db, ctx.business_id)
    inv_ds = [d for d in datasets if d.dataset_type == "inventory"]
    inv_df = pd.read_csv(StorageService().resolve_tenant_file(ctx.business_id, inv_ds[0].stored_rel_path)) if inv_ds else pd.DataFrame()
    gm = float(profile.get("default_gross_margin_rate", profile.get("gross_margin_rate", 0.25)))
    return evaluate_inventory_intelligence(
        tx_df=tx,
        inv_df=inv_df,
        business_id=ctx.business_id,
        currency=currency,
        gross_margin_rate=gm,
        planning_horizon_days=planning_horizon_days,
        review_period_days=review_period_days,
        annual_carrying_cost_rate=Decimal(str(carrying_cost_rate)),
        default_lead_time_days=default_lead_time_days,
        store_id=store_id,
        product_id=product_id,
        category=category,
        risk_level=risk_level,
        velocity_status=velocity_status,
    )


@router.get("/intelligence")
def get_inventory_intelligence(
    store_id: Optional[str] = Query(default=None),
    product_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    risk_level: Optional[str] = Query(default=None),
    velocity_status: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    planning_horizon_days: int = Query(default=30, ge=1, le=365),
    review_period_days: int = Query(default=7, ge=1, le=90),
    carrying_cost_rate: float = Query(default=0.20, ge=0.0, le=1.0),
    default_lead_time_days: Optional[float] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    res = _run_unified_inventory(
        db, ctx, store_id, product_id, category, risk_level, velocity_status,
        start_date, end_date, planning_horizon_days, review_period_days, carrying_cost_rate, default_lead_time_days,
    )
    items = res["items"]
    paged = items[offset: offset + limit]
    return {
        "summary": res["summary"].model_dump(mode="json"),
        "total_count": len(items),
        "limit": limit,
        "offset": offset,
        "items": [i.model_dump(mode="json") for i in paged],
    }


@router.get("/excess")
def get_excess_inventory(
    store_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    planning_horizon_days: int = Query(default=30, ge=1, le=365),
    default_lead_time_days: Optional[float] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    res = _run_unified_inventory(db, ctx, store_id, None, category, None, None, None, None, planning_horizon_days, 7, 0.20, default_lead_time_days)
    excess = [i for i in res["items"] if i.is_excess]
    return {"total_count": len(excess), "items": [i.model_dump(mode="json") for i in excess[offset: offset + limit]]}


@router.get("/slow-moving")
def get_slow_moving_and_dead_stock(
    store_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    res = _run_unified_inventory(db, ctx, store_id, None, category)
    slow = [i for i in res["items"] if i.velocity_status in ("SLOW_MOVING", "DEAD_STOCK")]
    return {"total_count": len(slow), "items": [i.model_dump(mode="json") for i in slow[offset: offset + limit]]}


@router.get("/reorder-suggestions")
def get_reorder_suggestions(
    store_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    review_period_days: int = Query(default=7, ge=1, le=90),
    default_lead_time_days: Optional[float] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    res = _run_unified_inventory(db, ctx, store_id, None, category, None, None, None, None, 30, review_period_days, 0.20, default_lead_time_days)
    roq = [i for i in res["items"] if (i.suggested_reorder_qty or 0.0) > 0]
    return {"total_count": len(roq), "items": [i.model_dump(mode="json") for i in roq[offset: offset + limit]]}


@router.get("/stockout-risks")
def get_stockout_risks(
    store_id: Optional[str] = Query(default=None),
    product_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    risk_level: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    default_lead_time_days: Optional[float] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    res = _run_unified_inventory(db, ctx, store_id, product_id, category, risk_level, None, start_date, end_date, 30, 7, 0.20, default_lead_time_days)
    items = res["items"]
    return {
        "summary": res["summary"].model_dump(mode="json"),
        "total_count": len(items),
        "items": [i.model_dump(mode="json") for i in items[offset: offset + limit]],
    }


@router.get("/coverage")
def get_inventory_coverage(
    store_id: Optional[str] = Query(default=None),
    product_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    default_lead_time_days: Optional[float] = Query(default=None),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    res = _run_unified_inventory(db, ctx, store_id, product_id, category, None, None, None, None, 30, 7, 0.20, default_lead_time_days)
    return {
        "business_id": ctx.business_id,
        "coverage": [
            {
                "store_id": i.store_id,
                "product_id": i.product_id,
                "available_quantity": i.available_quantity,
                "forecast_daily_demand": i.forecast_daily_demand,
                "days_of_inventory": i.days_of_inventory,
                "supplier_lead_time_days": i.supplier_lead_time_days,
                "reorder_threshold": i.reorder_threshold,
                "risk_level": i.risk_level,
                "inventory_turnover": i.inventory_turnover,
                "days_inventory_outstanding": i.days_inventory_outstanding,
            }
            for i in res["items"]
        ],
    }


@router.get("/stockout-summary")
def get_stockout_summary(
    store_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    default_lead_time_days: Optional[float] = Query(default=None),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    res = _run_unified_inventory(db, ctx, store_id, None, category, None, None, None, None, 30, 7, 0.20, default_lead_time_days)
    return res["summary"].model_dump(mode="json")
