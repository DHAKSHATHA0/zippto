"""Store management & onboarding completion status endpoints."""

from typing import List, Optional
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.dependencies import get_tenant_context
from backend.core.exceptions import NotFoundError
from backend.core.permissions import Permission
from backend.core.tenant_context import TenantContext
from backend.database.connection import get_db
from backend.database.models import Store
from backend.database.repositories import TenantRepository
from backend.services.data_quality_service import DataQualityService
from backend.services.subscription_service import SubscriptionService

router = APIRouter(prefix="/businesses/{business_id}", tags=["Stores & Onboarding"])


class StoreCreateRequest(BaseModel):
    store_name: str = Field(..., min_length=1, max_length=255)
    city: str = Field(..., min_length=1, max_length=128)
    store_type: str = Field(default="retail", max_length=64)


class StoreUpdateRequest(BaseModel):
    store_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    city: Optional[str] = Field(default=None, min_length=1, max_length=128)
    store_type: Optional[str] = Field(default=None, max_length=64)


def _store_dto(s: Store) -> dict:
    return {
        "store_id": s.store_id,
        "business_id": s.business_id,
        "store_name": s.store_name,
        "city": s.city,
        "store_type": s.store_type,
        "schema_version": s.schema_version,
    }


@router.get("/stores", response_model=List[dict])
def list_stores(ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    ctx.assert_permission(Permission.VIEW_ANALYTICS)
    rows = list(db.scalars(select(Store).where(Store.business_id == ctx.business_id)).all())
    return [_store_dto(r) for r in rows]


@router.post("/stores", status_code=status.HTTP_201_CREATED)
def create_store(
    req: StoreCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    ctx.assert_permission(Permission.MANAGE_OPERATIONS)
    SubscriptionService.check_store_limit(db, ctx.business_id)
    store = Store(
        business_id=ctx.business_id,
        store_name=req.store_name.strip(),
        city=req.city.strip(),
        store_type=req.store_type.strip(),
    )
    db.add(store)
    db.flush()
    TenantRepository.record_audit(
        db,
        action="STORE_CREATED",
        actor_user_id=ctx.user_id,
        business_id=ctx.business_id,
        resource_id=store.store_id,
        metadata={"store_name": store.store_name, "city": store.city},
    )
    db.commit()
    db.refresh(store)
    return _store_dto(store)


@router.patch("/stores/{store_id}")
def update_store(
    store_id: str,
    req: StoreUpdateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    ctx.assert_permission(Permission.MANAGE_OPERATIONS)
    store = db.scalar(select(Store).where(Store.business_id == ctx.business_id, Store.store_id == store_id))
    if store is None:
        raise NotFoundError("Store not found in this workspace.")
    if req.store_name is not None:
        store.store_name = req.store_name.strip()
    if req.city is not None:
        store.city = req.city.strip()
    if req.store_type is not None:
        store.store_type = req.store_type.strip()
    db.commit()
    db.refresh(store)
    return _store_dto(store)


@router.get("/onboarding/status")
def get_onboarding_status(ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    ctx.assert_permission(Permission.VIEW_ANALYTICS)
    biz = TenantRepository.get_business_scoped(db, ctx.business_id)
    dq = DataQualityService.assess_business(db, ctx.business_id, is_demo=ctx.is_demo)
    sub = SubscriptionService.get_effective_limits(db, ctx.business_id)
    members_count = len(TenantRepository.list_members(db, ctx.business_id))
    has_stores = dq["configured_stores"] > 0 or dq["record_counts_by_type"]["stores"] > 0 or ctx.is_demo
    has_sales = dq["record_counts_by_type"]["sales_transactions"] > 0 or ctx.is_demo

    steps = [
        {"step": "business_profile", "label": "Business profile & capability configured", "completed": biz is not None},
        {"step": "stores_configured", "label": "At least one store configured", "completed": has_stores},
        {"step": "sales_imported", "label": "Sales transactions imported", "completed": has_sales},
        {"step": "team_reviewed", "label": "Team & roles configured", "completed": members_count >= 1},
    ]
    completed_count = sum(1 for s in steps if s["completed"])
    return {
        "business_id": ctx.business_id,
        "business_name": biz.business_name if biz else "",
        "is_demo": ctx.is_demo,
        "plan_code": sub["plan_code"],
        "subscription_status": sub["status"],
        "completion_pct": round((completed_count / len(steps)) * 100),
        "onboarding_complete": all(s["completed"] for s in steps),
        "steps": steps,
        "feature_readiness": dq["feature_readiness"],
    }
