"""Internal product usage & pilot measurement analytics (kept strictly separate from customer financials)."""

from decimal import Decimal
from typing import Any, Dict, Optional
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.database.models import (
    ActionRecommendation,
    Business,
    DatasetImport,
    ProductUsageEvent,
    User,
)


class ProductAnalyticsService:
    @staticmethod
    def record_event(
        db: Session,
        event_type: str,
        feature_name: str,
        business_id: Optional[str] = None,
        user_id: Optional[str] = None,
        status_code: Optional[int] = None,
        latency_ms: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        ev = ProductUsageEvent(
            business_id=business_id,
            user_id=user_id,
            event_type=event_type,
            feature_name=feature_name,
            status_code=status_code,
            latency_ms=Decimal(str(round(latency_ms, 2))) if latency_ms is not None else None,
            metadata_json=dict(metadata or {}),
        )
        db.add(ev)
        db.flush()

    @staticmethod
    def get_platform_summary(db: Session, business_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Return tenant-safe aggregated operational & pilot metrics.
        When `business_id` is provided, scopes import/action counts to that tenant only.
        """
        active_businesses = int(
            db.scalar(select(func.count()).select_from(Business).where(Business.status == "ACTIVE")) or 0
        )
        active_users = int(
            db.scalar(select(func.count()).select_from(User).where(User.is_active.is_(True))) or 0
        )

        imp_stmt = select(DatasetImport)
        rec_stmt = select(ActionRecommendation)
        ev_stmt = select(ProductUsageEvent)
        if business_id:
            imp_stmt = imp_stmt.where(DatasetImport.business_id == business_id)
            rec_stmt = rec_stmt.where(ActionRecommendation.business_id == business_id)
            ev_stmt = ev_stmt.where(ProductUsageEvent.business_id == business_id)

        imports = list(db.scalars(imp_stmt).all())
        recs = list(db.scalars(rec_stmt).all())
        events = list(db.scalars(ev_stmt).all())

        total_imports = len(imports)
        completed_imports = sum(1 for i in imports if i.status == "COMPLETED")
        failed_imports = sum(1 for i in imports if i.status == "FAILED")
        import_success_rate = round((completed_imports / total_imports) * 100.0, 2) if total_imports else 0.0

        total_rows = sum(int(i.row_count or 0) for i in imports)
        accepted_rows = sum(int(i.accepted_rows or 0) for i in imports)
        usable_record_pct = round((accepted_rows / total_rows) * 100.0, 2) if total_rows else 0.0

        recs_generated = len(recs)
        recs_approved = sum(1 for r in recs if r.status in {"APPROVED", "IN_PROGRESS", "COMPLETED"})
        recs_completed = sum(1 for r in recs if r.status == "COMPLETED")

        feature_counts: Dict[str, int] = {}
        api_errors = 0
        for e in events:
            feature_counts[e.feature_name] = feature_counts.get(e.feature_name, 0) + 1
            if e.status_code and e.status_code >= 500:
                api_errors += 1

        return {
            "scope": business_id or "platform_aggregate",
            "active_businesses": active_businesses if not business_id else 1,
            "active_users": active_users if not business_id else None,
            "imported_datasets": total_imports,
            "completed_imports": completed_imports,
            "failed_imports": failed_imports,
            "import_success_rate_pct": import_success_rate,
            "usable_records_pct": usable_record_pct,
            "recommendations_generated": recs_generated,
            "recommendations_approved": recs_approved,
            "recommendations_completed": recs_completed,
            "feature_usage": feature_counts,
            "api_errors_5xx": api_errors,
        }
