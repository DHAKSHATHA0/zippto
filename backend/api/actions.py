"""Tenant-scoped AI Action Agent endpoints under /api/v1/businesses/{business_id}/actions."""

from typing import Optional
from fastapi import APIRouter, Depends, Query, status
import pandas as pd
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.dependencies import get_tenant_context
from backend.core.permissions import Permission
from backend.core.tenant_context import TenantContext
from backend.database.connection import get_db
from backend.database.models import ActionRecommendation
from src.action_agent.recommendation_engine import RecommendationEngine
from src.action_agent.workflow_service import ActionWorkflowService

router = APIRouter(prefix="/businesses/{business_id}/actions", tags=["AI Action Agent"])


class ApproveRequest(BaseModel):
    comment: Optional[str] = None
    assigned_to_user_id: Optional[str] = None


class RejectRequest(BaseModel):
    rejection_reason: str = Field(..., min_length=3)
    comment: Optional[str] = None


class StatusUpdateRequest(BaseModel):
    status: str
    comment: Optional[str] = None
    assigned_to_user_id: Optional[str] = None


def _rec_dto(r: ActionRecommendation) -> dict:
    return {
        "recommendation_id": r.recommendation_id,
        "business_id": r.business_id,
        "source_intelligence": r.source_intelligence,
        "action_type": r.action_type,
        "store_id": r.store_id,
        "product_id": r.product_id,
        "category": r.category,
        "title": r.title,
        "problem_description": r.problem_description,
        "recommended_action": r.recommended_action,
        "reason_evidence": r.reason_evidence,
        "baseline_metrics": r.baseline_metrics,
        "expected_financial_impact": r.expected_financial_impact,
        "expected_operational_impact": r.expected_operational_impact,
        "assumptions_methodology": r.assumptions_methodology,
        "confidence_score": float(r.confidence_score),
        "data_quality_indicator": r.data_quality_indicator,
        "risk_level": r.risk_level,
        "priority_score": float(r.priority_score),
        "priority_factors": r.priority_factors,
        "simulation_result": r.simulation_result,
        "status": r.status,
        "assigned_to_user_id": r.assigned_to_user_id,
        "reviewed_by_user_id": r.reviewed_by_user_id,
        "reviewer_comments": r.reviewer_comments,
        "rejection_reason": r.rejection_reason,
        "created_at": r.created_at,
        "reviewed_at": r.reviewed_at,
    }


@router.post("/generate", status_code=status.HTTP_201_CREATED)
def generate_recommendations(ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    created = RecommendationEngine.generate_for_business(db, ctx)
    return {"created_count": len(created), "recommendations": [_rec_dto(r) for r in created]}


@router.get("/recommendations")
def list_recommendations(
    rec_status: Optional[str] = Query(default=None, alias="status"),
    priority_min: Optional[float] = Query(default=None),
    store_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    ctx.assert_permission(Permission.VIEW_RECOMMENDATIONS)
    stmt = select(ActionRecommendation).where(ActionRecommendation.business_id == ctx.business_id)
    if rec_status:
        stmt = stmt.where(ActionRecommendation.status == rec_status)
    if priority_min is not None:
        stmt = stmt.where(ActionRecommendation.priority_score >= priority_min)
    if store_id:
        stmt = stmt.where(ActionRecommendation.store_id == store_id)
    if category:
        stmt = stmt.where(ActionRecommendation.category == category)
    if start_date:
        stmt = stmt.where(ActionRecommendation.created_at >= pd.to_datetime(start_date, utc=True).to_pydatetime())
    if end_date:
        stmt = stmt.where(ActionRecommendation.created_at <= pd.to_datetime(end_date, utc=True).to_pydatetime())

    all_rows = list(db.scalars(stmt.order_by(ActionRecommendation.priority_score.desc())).all())
    return {
        "total_count": len(all_rows),
        "limit": limit,
        "offset": offset,
        "items": [_rec_dto(r) for r in all_rows[offset: offset + limit]],
    }


@router.get("/recommendations/{recommendation_id}")
def get_recommendation(recommendation_id: str, ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    ctx.assert_permission(Permission.VIEW_RECOMMENDATIONS)
    return _rec_dto(ActionWorkflowService.get_scoped_rec(db, ctx, recommendation_id))


@router.post("/recommendations/{recommendation_id}/simulate")
def simulate_rec(recommendation_id: str, ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    rec = ActionWorkflowService.run_and_attach_simulation(db, ctx, recommendation_id)
    return _rec_dto(rec)


@router.post("/recommendations/{recommendation_id}/approve")
def approve_rec(
    recommendation_id: str,
    req: ApproveRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    rec = ActionWorkflowService.approve(db, ctx, recommendation_id, comment=req.comment, assigned_to_user_id=req.assigned_to_user_id)
    return _rec_dto(rec)


@router.post("/recommendations/{recommendation_id}/reject")
def reject_rec(
    recommendation_id: str,
    req: RejectRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    rec = ActionWorkflowService.reject(db, ctx, recommendation_id, rejection_reason=req.rejection_reason, comment=req.comment)
    return _rec_dto(rec)


@router.patch("/recommendations/{recommendation_id}/status")
def update_rec_status(
    recommendation_id: str,
    req: StatusUpdateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    rec = ActionWorkflowService.transition_status(db, ctx, recommendation_id, req.status, comment=req.comment, assigned_to_user_id=req.assigned_to_user_id)
    return _rec_dto(rec)


@router.get("/recommendations/{recommendation_id}/history")
def get_rec_history(recommendation_id: str, ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    events = ActionWorkflowService.get_history(db, ctx, recommendation_id)
    return {
        "recommendation_id": recommendation_id,
        "history": [
            {
                "audit_id": e.audit_id,
                "actor_user_id": e.actor_user_id,
                "action": e.action,
                "from_status": e.from_status,
                "to_status": e.to_status,
                "comment": e.comment,
                "metadata": e.metadata_json,
                "created_at": e.created_at,
            }
            for e in events
        ],
    }


@router.get("/summary")
def get_action_summary(ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    ctx.assert_permission(Permission.VIEW_RECOMMENDATIONS)
    rows = list(db.scalars(select(ActionRecommendation).where(ActionRecommendation.business_id == ctx.business_id)).all())
    by_status = {}
    est_opportunity = 0.0
    for r in rows:
        by_status[r.status] = by_status.get(r.status, 0) + 1
        if r.status in ("PENDING_REVIEW", "APPROVED", "IN_PROGRESS", "COMPLETED"):
            est_opportunity += float((r.expected_financial_impact or {}).get("net_financial_impact", 0.0))
    return {
        "business_id": ctx.business_id,
        "total_recommendations": len(rows),
        "high_priority_count": sum(1 for r in rows if float(r.priority_score) >= 70.0),
        "counts_by_status": by_status,
        "estimated_financial_opportunity": round(est_opportunity, 2),
    }
