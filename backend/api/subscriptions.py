"""Subscription plans, assignment, and usage endpoints."""

from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user, get_tenant_context
from backend.core.permissions import Permission
from backend.core.tenant_context import TenantContext
from backend.database.connection import get_db
from backend.database.models import User
from backend.services.subscription_service import SubscriptionService

router = APIRouter(tags=["Subscriptions & Usage"])


class SubscriptionUpdateRequest(BaseModel):
    plan_code: Optional[str] = None
    status: Optional[str] = None
    custom_limits_override: Optional[Dict[str, Any]] = None


@router.get("/plans")
def list_plans(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    plans = SubscriptionService.ensure_default_plans(db)
    return [
        {
            "plan_code": p.plan_code,
            "plan_name": p.plan_name,
            "description": p.description,
            "limits": p.limits_json,
        }
        for p in plans
    ]


@router.get("/businesses/{business_id}/subscription")
def get_subscription(ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    ctx.assert_permission(Permission.VIEW_ANALYTICS)
    return SubscriptionService.get_effective_limits(db, ctx.business_id)


@router.put("/businesses/{business_id}/subscription")
def update_subscription(
    req: SubscriptionUpdateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    ctx.assert_permission(Permission.MANAGE_BUSINESS)
    sub = SubscriptionService.update_subscription(
        db=db,
        business_id=ctx.business_id,
        actor_user_id=ctx.user_id,
        plan_code=req.plan_code,
        status=req.status,
        custom_limits_override=req.custom_limits_override,
    )
    return SubscriptionService.get_effective_limits(db, sub.business_id)


@router.get("/businesses/{business_id}/usage")
def get_usage(ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    ctx.assert_permission(Permission.VIEW_ANALYTICS)
    return SubscriptionService.get_usage(db, ctx.business_id)
