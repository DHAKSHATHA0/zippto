"""Business membership & RBAC endpoints under /api/v1/businesses/{business_id}/members."""

from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.api.dependencies import get_tenant_context
from backend.core.tenant_context import TenantContext
from backend.database.connection import get_db
from backend.schemas.membership import MemberInviteRequest, MemberResponse
from backend.services.membership_service import MembershipService

router = APIRouter(prefix="/businesses/{business_id}/members", tags=["Memberships"])


@router.get("", response_model=List[MemberResponse])
def list_members(ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    rows = MembershipService.list_members(db, ctx)
    return [
        MemberResponse(
            membership_id=m.membership_id,
            user_id=u.user_id,
            email=u.email,
            full_name=u.full_name,
            role=m.role,
            created_at=m.created_at,
        )
        for m, u in rows
    ]


@router.post("", response_model=MemberResponse, status_code=status.HTTP_201_CREATED)
def add_member(
    req: MemberInviteRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    m, u = MembershipService.add_member(db, ctx, email=req.email, role=req.role)
    return MemberResponse(
        membership_id=m.membership_id,
        user_id=u.user_id,
        email=u.email,
        full_name=u.full_name,
        role=m.role,
        created_at=m.created_at,
    )


@router.delete("/{target_user_id}", status_code=status.HTTP_200_OK)
def remove_member(
    target_user_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    MembershipService.remove_member(db, ctx, target_user_id)
    return {"message": "Member removed."}
