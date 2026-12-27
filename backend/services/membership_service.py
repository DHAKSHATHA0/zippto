"""Business membership and role management."""

from sqlalchemy.orm import Session

from backend.core.exceptions import ConflictError, NotFoundError, ValidationError
from backend.core.permissions import Permission, Role
from backend.core.tenant_context import TenantContext
from backend.database.models import Membership
from backend.database.repositories import TenantRepository
from backend.services.subscription_service import SubscriptionService


class MembershipService:
    @staticmethod
    def list_members(db: Session, ctx: TenantContext) -> list:
        ctx.assert_permission(Permission.VIEW_ANALYTICS)
        return TenantRepository.list_members(db, ctx.business_id)

    @staticmethod
    def add_member(db: Session, ctx: TenantContext, email: str, role: str) -> tuple:
        ctx.assert_permission(Permission.MANAGE_MEMBERS)
        SubscriptionService.check_member_limit(db, ctx.business_id)
        user = TenantRepository.get_user_by_email(db, email)
        if user is None:
            raise NotFoundError(f"User with email '{email}' not found. Ask them to register first.")

        existing = TenantRepository.get_membership(db, user.user_id, ctx.business_id)
        if existing is not None:
            raise ConflictError("User is already a member of this business.")

        m = Membership(user_id=user.user_id, business_id=ctx.business_id, role=Role(role).value)
        db.add(m)
        db.flush()
        TenantRepository.record_audit(
            db,
            action="MEMBER_ADDED",
            actor_user_id=ctx.user_id,
            business_id=ctx.business_id,
            resource_id=user.user_id,
            metadata={"role": role},
        )
        db.commit()
        db.refresh(m)
        return m, user

    @staticmethod
    def remove_member(db: Session, ctx: TenantContext, target_user_id: str) -> None:
        ctx.assert_permission(Permission.MANAGE_MEMBERS)
        m = TenantRepository.get_membership(db, target_user_id, ctx.business_id)
        if m is None:
            raise NotFoundError("Membership not found.")

        if m.role == Role.OWNER.value:
            owners = [
                mem for mem, _ in TenantRepository.list_members(db, ctx.business_id)
                if mem.role == Role.OWNER.value
            ]
            if len(owners) <= 1:
                raise ValidationError("Cannot remove the last OWNER of a business.")

        db.delete(m)
        TenantRepository.record_audit(
            db,
            action="MEMBER_REMOVED",
            actor_user_id=ctx.user_id,
            business_id=ctx.business_id,
            resource_id=target_user_id,
        )
        db.commit()
