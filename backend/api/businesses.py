"""Business workspace endpoints under /api/v1/businesses."""

from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user, get_tenant_context
from backend.core.permissions import Permission
from backend.core.tenant_context import TenantContext
from backend.database.connection import get_db
from backend.database.models import User
from backend.database.repositories import TenantRepository
from backend.schemas.business import BusinessCreateRequest, BusinessResponse, BusinessUpdateRequest
from backend.services.business_service import BusinessService

router = APIRouter(prefix="/businesses", tags=["Businesses"])


def _biz_dto(biz, role: str = None, profile: dict = None) -> BusinessResponse:
    return BusinessResponse(
        business_id=biz.business_id,
        business_name=biz.business_name,
        business_type=biz.business_type,
        description=biz.description,
        country=biz.country,
        currency=biz.currency,
        timezone=biz.timezone,
        is_demo=biz.is_demo,
        status=biz.status,
        role=role,
        capability_profile=profile,
        created_at=biz.created_at,
        updated_at=biz.updated_at,
    )


@router.post("", response_model=BusinessResponse, status_code=status.HTTP_201_CREATED)
def create_business(req: BusinessCreateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    biz, cfg = BusinessService.create_business(
        db=db,
        owner_user_id=user.user_id,
        business_name=req.business_name,
        business_type=req.business_type,
        description=req.description,
        country=req.country,
        currency=req.currency,
        timezone=req.timezone,
    )
    return _biz_dto(biz, role="OWNER", profile=cfg.capability_profile)


@router.get("", response_model=List[BusinessResponse])
def list_businesses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = BusinessService.list_user_businesses(db, user.user_id)
    return [_biz_dto(i["business"], role=i["role"], profile=i["capability_profile"]) for i in items]


@router.get("/{business_id}", response_model=BusinessResponse)
def get_business(ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    ctx.assert_permission(Permission.VIEW_ANALYTICS)
    biz = TenantRepository.get_business_scoped(db, ctx.business_id)
    cfg = TenantRepository.get_business_config(db, ctx.business_id)
    return _biz_dto(biz, role=ctx.role.value, profile=cfg.capability_profile if cfg else {})


@router.patch("/{business_id}", response_model=BusinessResponse)
def update_business(
    req: BusinessUpdateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    biz, cfg = BusinessService.update_business(db, ctx, req.model_dump(exclude_unset=True))
    return _biz_dto(biz, role=ctx.role.value, profile=cfg.capability_profile if cfg else {})
