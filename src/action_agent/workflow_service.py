"""Human-controlled approval workflow and immutable audit trail."""

from datetime import datetime, timezone
from typing import Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.exceptions import NotFoundError, ValidationError
from backend.core.permissions import Permission
from backend.core.tenant_context import TenantContext
from backend.database.models import ActionAuditEvent, ActionRecommendation
from src.action_agent.simulator_bridge import simulate_recommendation

VALID_TRANSITIONS: Dict[str, set] = {
    "PENDING_REVIEW": {"APPROVED", "REJECTED", "CANCELLED", "EXPIRED"},
    "APPROVED": {"IN_PROGRESS", "CANCELLED"},
    "IN_PROGRESS": {"COMPLETED", "CANCELLED"},
    "REJECTED": set(),
    "COMPLETED": set(),
    "CANCELLED": set(),
    "EXPIRED": set(),
}


class ActionWorkflowService:
    @staticmethod
    def get_scoped_rec(db: Session, ctx: TenantContext, recommendation_id: str) -> ActionRecommendation:
        rec = db.scalar(
            select(ActionRecommendation).where(
                ActionRecommendation.business_id == ctx.business_id,
                ActionRecommendation.recommendation_id == recommendation_id,
            )
        )
        if rec is None:
            raise NotFoundError("Recommendation not found for this business.")
        return rec

    @staticmethod
    def run_and_attach_simulation(db: Session, ctx: TenantContext, recommendation_id: str) -> ActionRecommendation:
        ctx.assert_permission(Permission.GENERATE_RECOMMENDATIONS)
        rec = ActionWorkflowService.get_scoped_rec(db, ctx, recommendation_id)
        sim = simulate_recommendation(db, ctx, rec)
        rec.simulation_result = sim
        db.add(ActionAuditEvent(
            business_id=ctx.business_id,
            recommendation_id=rec.recommendation_id,
            actor_user_id=ctx.user_id,
            action="SIMULATION_EXECUTED",
            from_status=rec.status,
            to_status=rec.status,
            metadata_json={"engine": sim.get("engine")},
        ))
        db.commit()
        db.refresh(rec)
        return rec

    @staticmethod
    def approve(
        db: Session,
        ctx: TenantContext,
        recommendation_id: str,
        comment: Optional[str] = None,
        assigned_to_user_id: Optional[str] = None,
    ) -> ActionRecommendation:
        ctx.assert_permission(Permission.REVIEW_RECOMMENDATIONS)
        rec = ActionWorkflowService.get_scoped_rec(db, ctx, recommendation_id)
        if "APPROVED" not in VALID_TRANSITIONS.get(rec.status, set()):
            raise ValidationError(f"Cannot approve recommendation from status '{rec.status}'.")

        prev = rec.status
        rec.status = "APPROVED"
        rec.reviewed_by_user_id = ctx.user_id
        rec.reviewed_at = datetime.now(timezone.utc)
        if comment:
            rec.reviewer_comments = comment
        if assigned_to_user_id:
            rec.assigned_to_user_id = assigned_to_user_id

        db.add(ActionAuditEvent(
            business_id=ctx.business_id,
            recommendation_id=rec.recommendation_id,
            actor_user_id=ctx.user_id,
            action="APPROVED",
            from_status=prev,
            to_status="APPROVED",
            comment=comment,
            metadata_json={"assigned_to_user_id": assigned_to_user_id, "advisory_only": True},
        ))
        db.commit()
        db.refresh(rec)
        return rec

    @staticmethod
    def reject(
        db: Session,
        ctx: TenantContext,
        recommendation_id: str,
        rejection_reason: str,
        comment: Optional[str] = None,
    ) -> ActionRecommendation:
        ctx.assert_permission(Permission.REVIEW_RECOMMENDATIONS)
        if not rejection_reason or not rejection_reason.strip():
            raise ValidationError("A rejection_reason is required when rejecting a recommendation.")
        rec = ActionWorkflowService.get_scoped_rec(db, ctx, recommendation_id)
        if "REJECTED" not in VALID_TRANSITIONS.get(rec.status, set()):
            raise ValidationError(f"Cannot reject recommendation from status '{rec.status}'.")

        prev = rec.status
        rec.status = "REJECTED"
        rec.rejection_reason = rejection_reason.strip()
        rec.reviewed_by_user_id = ctx.user_id
        rec.reviewed_at = datetime.now(timezone.utc)
        if comment:
            rec.reviewer_comments = comment

        db.add(ActionAuditEvent(
            business_id=ctx.business_id,
            recommendation_id=rec.recommendation_id,
            actor_user_id=ctx.user_id,
            action="REJECTED",
            from_status=prev,
            to_status="REJECTED",
            comment=comment or rejection_reason,
            metadata_json={"rejection_reason": rec.rejection_reason},
        ))
        db.commit()
        db.refresh(rec)
        return rec

    @staticmethod
    def transition_status(
        db: Session,
        ctx: TenantContext,
        recommendation_id: str,
        new_status: str,
        comment: Optional[str] = None,
        assigned_to_user_id: Optional[str] = None,
    ) -> ActionRecommendation:
        ctx.assert_permission(Permission.REVIEW_RECOMMENDATIONS)
        rec = ActionWorkflowService.get_scoped_rec(db, ctx, recommendation_id)
        if new_status not in VALID_TRANSITIONS.get(rec.status, set()):
            raise ValidationError(f"Invalid status transition: '{rec.status}' -> '{new_status}'.")

        prev = rec.status
        rec.status = new_status
        if comment:
            rec.reviewer_comments = comment
        if assigned_to_user_id:
            rec.assigned_to_user_id = assigned_to_user_id

        db.add(ActionAuditEvent(
            business_id=ctx.business_id,
            recommendation_id=rec.recommendation_id,
            actor_user_id=ctx.user_id,
            action=f"STATUS_CHANGED_TO_{new_status}",
            from_status=prev,
            to_status=new_status,
            comment=comment,
        ))
        db.commit()
        db.refresh(rec)
        return rec

    @staticmethod
    def get_history(db: Session, ctx: TenantContext, recommendation_id: str) -> List[ActionAuditEvent]:
        ctx.assert_permission(Permission.VIEW_RECOMMENDATIONS)
        ActionWorkflowService.get_scoped_rec(db, ctx, recommendation_id)
        return list(
            db.scalars(
                select(ActionAuditEvent)
                .where(
                    ActionAuditEvent.business_id == ctx.business_id,
                    ActionAuditEvent.recommendation_id == recommendation_id,
                )
                .order_by(ActionAuditEvent.created_at.asc())
            ).all()
        )
