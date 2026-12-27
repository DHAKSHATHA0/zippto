"""FastAPI profitability endpoints under /api/v1/businesses/{business_id}/profitability."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
import pandas as pd
from sqlalchemy.orm import Session

from backend.api.dependencies import get_tenant_context
from backend.core.tenant_context import TenantContext
from backend.database.connection import get_db
from src.profit_intelligence.aggregation_engine import (
    aggregate_by_category,
    aggregate_by_product,
    aggregate_by_store,
)
from src.profit_intelligence.data_adapter import load_tenant_financial_frames
from src.profit_intelligence.profitability_engine import compute_profitability
from src.profit_intelligence.trend_engine import compute_trends
from src.profit_intelligence.validation import validate_financial_inputs

router = APIRouter(prefix="/businesses/{business_id}/profitability", tags=["Profitability Engine"])


def _previous_window(start_date: Optional[str], end_date: Optional[str], compare: str):
    if not start_date or not end_date or compare == "none":
        return None, None, None
    s = pd.to_datetime(start_date)
    e = pd.to_datetime(end_date)
    if compare == "yoy":
        return (s - pd.DateOffset(years=1)).strftime("%Y-%m-%d"), (e - pd.DateOffset(years=1)).strftime("%Y-%m-%d"), "Year-over-Year"
    delta = e - s + pd.Timedelta(days=1)
    prev_e = s - pd.Timedelta(days=1)
    prev_s = prev_e - delta + pd.Timedelta(days=1)
    return prev_s.strftime("%Y-%m-%d"), prev_e.strftime("%Y-%m-%d"), "Previous Equivalent Period"


@router.get("/summary")
def profitability_summary(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    store_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    tx, op_costs, profile, currency, tz = load_tenant_financial_frames(
        db, ctx, start_date=start_date, end_date=end_date, store_id=store_id, category=category
    )
    dq = validate_financial_inputs(tx, expected_currency=currency, expected_timezone=tz)
    metrics = compute_profitability(tx, op_costs, profile)
    return {
        "business_id": ctx.business_id,
        "currency": currency,
        "timezone": tz,
        "data_quality": dq.model_dump(),
        "metrics": metrics.model_dump(mode="json"),
    }


@router.get("/stores")
def profitability_stores(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    store_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    compare: str = Query(default="none", pattern="^(none|previous_equivalent|yoy)$"),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    tx, op_costs, profile, currency, tz = load_tenant_financial_frames(
        db, ctx, start_date=start_date, end_date=end_date, store_id=store_id, category=category
    )
    dq = validate_financial_inputs(tx, expected_currency=currency, expected_timezone=tz)

    ps, pe, label = _previous_window(start_date, end_date, compare)
    prev_tx, prev_costs = None, None
    if ps and pe:
        prev_tx, prev_costs, _, _, _ = load_tenant_financial_frames(
            db, ctx, start_date=ps, end_date=pe, store_id=store_id, category=category
        )

    rows = aggregate_by_store(tx, op_costs, profile, prev_tx, prev_costs, label)
    return {
        "business_id": ctx.business_id,
        "currency": currency,
        "data_quality": dq.model_dump(),
        "stores": [r.model_dump(mode="json") for r in rows],
    }


@router.get("/products")
def profitability_products(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    store_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    tx, _, profile, currency, tz = load_tenant_financial_frames(
        db, ctx, start_date=start_date, end_date=end_date, store_id=store_id, category=category
    )
    dq = validate_financial_inputs(tx, expected_currency=currency, expected_timezone=tz)
    rows = aggregate_by_product(tx, profile)
    return {
        "business_id": ctx.business_id,
        "currency": currency,
        "data_quality": dq.model_dump(),
        "products": [r.model_dump(mode="json") for r in rows],
    }


@router.get("/categories")
def profitability_categories(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    store_id: Optional[str] = Query(default=None),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    tx, _, _, currency, tz = load_tenant_financial_frames(
        db, ctx, start_date=start_date, end_date=end_date, store_id=store_id
    )
    dq = validate_financial_inputs(tx, expected_currency=currency, expected_timezone=tz)
    rows = aggregate_by_category(tx)
    return {
        "business_id": ctx.business_id,
        "currency": currency,
        "data_quality": dq.model_dump(),
        "categories": [r.model_dump(mode="json") for r in rows],
    }


@router.get("/trends")
def profitability_trends(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    store_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    granularity: str = Query(default="daily", pattern="^(daily|monthly)$"),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    tx, op_costs, profile, currency, tz = load_tenant_financial_frames(
        db, ctx, start_date=start_date, end_date=end_date, store_id=store_id, category=category
    )
    dq = validate_financial_inputs(tx, expected_currency=currency, expected_timezone=tz)
    pts = compute_trends(tx, op_costs, profile, granularity=granularity)
    return {
        "business_id": ctx.business_id,
        "currency": currency,
        "granularity": granularity,
        "data_quality": dq.model_dump(),
        "trends": [p.model_dump(mode="json") for p in pts],
    }
