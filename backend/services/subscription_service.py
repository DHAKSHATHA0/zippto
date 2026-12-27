"""Configurable SaaS subscription plans, usage tracking, and server-side limit enforcement."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.core.exceptions import AuthorizationError, NotFoundError, ValidationError
from backend.database.models import (
    BusinessSubscription,
    Membership,
    Store,
    SubscriptionPlan,
    UsageRecord,
)
from backend.database.repositories import TenantRepository

DEFAULT_PLANS: List[Dict[str, Any]] = [
    {
        "plan_code": "STARTER",
        "plan_name": "Starter",
        "description": "Pilot and small single/multi-store retail teams.",
        "limits_json": {
            "max_stores": 5,
            "max_members": 5,
            "max_monthly_imported_rows": 50000,
            "data_retention_days": 90,
            "api_rate_limit_per_min": 60,
            "allowed_features": [
                "profitability",
                "profit_radar",
                "demand_intelligence",
                "stockout_intelligence",
                "action_agent",
            ],
        },
    },
    {
        "plan_code": "GROWTH",
        "plan_name": "Growth",
        "description": "Scaling multi-store retail chains with extended history.",
        "limits_json": {
            "max_stores": 25,
            "max_members": 25,
            "max_monthly_imported_rows": 500000,
            "data_retention_days": 365,
            "api_rate_limit_per_min": 240,
            "allowed_features": [
                "profitability",
                "profit_radar",
                "demand_intelligence",
                "stockout_intelligence",
                "action_agent",
                "digital_twin",
            ],
        },
    },
    {
        "plan_code": "ENTERPRISE",
        "plan_name": "Enterprise",
        "description": "Unlimited stores, custom retention, and dedicated SLA.",
        "limits_json": {
            "max_stores": 1000,
            "max_members": 500,
            "max_monthly_imported_rows": 10000000,
            "data_retention_days": 1825,
            "api_rate_limit_per_min": 1200,
            "allowed_features": [
                "profitability",
                "profit_radar",
                "demand_intelligence",
                "stockout_intelligence",
                "action_agent",
                "digital_twin",
                "custom_exports",
            ],
        },
    },
]


class SubscriptionService:
    @staticmethod
    def ensure_default_plans(db: Session) -> List[SubscriptionPlan]:
        existing = {p.plan_code: p for p in db.scalars(select(SubscriptionPlan)).all()}
        created = False
        for spec in DEFAULT_PLANS:
            if spec["plan_code"] not in existing:
                db.add(
                    SubscriptionPlan(
                        plan_code=spec["plan_code"],
                        plan_name=spec["plan_name"],
                        description=spec["description"],
                        limits_json=dict(spec["limits_json"]),
                        is_active=True,
                    )
                )
                created = True
        if created:
            db.flush()
        return list(db.scalars(select(SubscriptionPlan).where(SubscriptionPlan.is_active.is_(True))).all())

    @staticmethod
    def get_or_create_subscription(db: Session, business_id: str) -> BusinessSubscription:
        SubscriptionService.ensure_default_plans(db)
        sub = db.scalar(select(BusinessSubscription).where(BusinessSubscription.business_id == business_id))
        if sub is None:
            sub = BusinessSubscription(
                business_id=business_id,
                plan_code="STARTER",
                status="TRIAL",
                trial_ends_at=datetime.now(timezone.utc) + timedelta(days=30),
                custom_limits_override={},
            )
            db.add(sub)
            db.flush()
        return sub

    @staticmethod
    def get_effective_limits(db: Session, business_id: str) -> Dict[str, Any]:
        sub = SubscriptionService.get_or_create_subscription(db, business_id)
        plan = db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.plan_code == sub.plan_code))
        base = dict(plan.limits_json) if plan else dict(DEFAULT_PLANS[0]["limits_json"])
        if sub.custom_limits_override:
            base.update(sub.custom_limits_override)
        return {
            "subscription_id": sub.subscription_id,
            "business_id": business_id,
            "plan_code": sub.plan_code,
            "status": sub.status,
            "trial_ends_at": sub.trial_ends_at.isoformat() if sub.trial_ends_at else None,
            "limits": base,
        }

    @staticmethod
    def update_subscription(
        db: Session,
        business_id: str,
        actor_user_id: str,
        plan_code: Optional[str] = None,
        status: Optional[str] = None,
        custom_limits_override: Optional[Dict[str, Any]] = None,
    ) -> BusinessSubscription:
        SubscriptionService.ensure_default_plans(db)
        sub = SubscriptionService.get_or_create_subscription(db, business_id)
        if plan_code is not None:
            plan_upper = plan_code.strip().upper()
            plan = db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.plan_code == plan_upper))
            if plan is None:
                raise NotFoundError(f"Unknown subscription plan '{plan_code}'.")
            sub.plan_code = plan_upper
        if status is not None:
            allowed_statuses = {"TRIAL", "ACTIVE", "PAST_DUE", "SUSPENDED"}
            st_upper = status.strip().upper()
            if st_upper not in allowed_statuses:
                raise ValidationError(f"Invalid subscription status '{status}'. Allowed: {sorted(allowed_statuses)}")
            sub.status = st_upper
        if custom_limits_override is not None:
            sub.custom_limits_override = dict(custom_limits_override)

        TenantRepository.record_audit(
            db,
            action="SUBSCRIPTION_UPDATED",
            actor_user_id=actor_user_id,
            business_id=business_id,
            resource_id=sub.subscription_id,
            metadata={"plan_code": sub.plan_code, "status": sub.status},
        )
        db.commit()
        db.refresh(sub)
        return sub

    @staticmethod
    def _current_period_ym() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m")

    @staticmethod
    def get_usage(db: Session, business_id: str) -> Dict[str, Any]:
        ym = SubscriptionService._current_period_ym()
        rec = db.scalar(
            select(UsageRecord).where(
                UsageRecord.business_id == business_id,
                UsageRecord.period_ym == ym,
            )
        )
        stores_count = int(db.scalar(select(func.count()).select_from(Store).where(Store.business_id == business_id)) or 0)
        members_count = int(
            db.scalar(select(func.count()).select_from(Membership).where(Membership.business_id == business_id)) or 0
        )
        eff = SubscriptionService.get_effective_limits(db, business_id)
        return {
            "business_id": business_id,
            "period_ym": ym,
            "plan_code": eff["plan_code"],
            "status": eff["status"],
            "stores_used": stores_count,
            "members_used": members_count,
            "monthly_imported_rows": int(rec.imported_rows) if rec else 0,
            "monthly_api_calls": int(rec.api_calls) if rec else 0,
            "limits": eff["limits"],
        }

    @staticmethod
    def check_store_limit(db: Session, business_id: str) -> None:
        eff = SubscriptionService.get_effective_limits(db, business_id)
        if eff["status"] == "SUSPENDED":
            raise AuthorizationError("Subscription is SUSPENDED. Store creation is disabled.")
        max_stores = int(eff["limits"].get("max_stores", 5))
        current = int(db.scalar(select(func.count()).select_from(Store).where(Store.business_id == business_id)) or 0)
        if current >= max_stores:
            raise AuthorizationError(
                f"Store limit reached ({current}/{max_stores}) on plan '{eff['plan_code']}'. Upgrade plan to add more stores."
            )

    @staticmethod
    def check_member_limit(db: Session, business_id: str) -> None:
        eff = SubscriptionService.get_effective_limits(db, business_id)
        if eff["status"] == "SUSPENDED":
            raise AuthorizationError("Subscription is SUSPENDED. Member invitations are disabled.")
        max_members = int(eff["limits"].get("max_members", 5))
        current = int(
            db.scalar(select(func.count()).select_from(Membership).where(Membership.business_id == business_id)) or 0
        )
        if current >= max_members:
            raise AuthorizationError(
                f"Team member limit reached ({current}/{max_members}) on plan '{eff['plan_code']}'."
            )

    @staticmethod
    def check_and_record_import_rows(db: Session, business_id: str, new_rows: int) -> None:
        eff = SubscriptionService.get_effective_limits(db, business_id)
        if eff["status"] == "SUSPENDED":
            raise AuthorizationError("Subscription is SUSPENDED. Data imports are disabled.")
        max_rows = int(eff["limits"].get("max_monthly_imported_rows", 50000))
        ym = SubscriptionService._current_period_ym()
        rec = db.scalar(
            select(UsageRecord).where(UsageRecord.business_id == business_id, UsageRecord.period_ym == ym)
        )
        if rec is None:
            rec = UsageRecord(business_id=business_id, period_ym=ym, imported_rows=0, api_calls=0)
            db.add(rec)
            db.flush()
        if rec.imported_rows + new_rows > max_rows:
            raise AuthorizationError(
                f"Monthly imported row limit exceeded ({rec.imported_rows + new_rows}/{max_rows}) on plan '{eff['plan_code']}'."
            )
        rec.imported_rows += int(new_rows)
        db.flush()

    @staticmethod
    def assert_feature_access(db: Session, business_id: str, feature_name: str) -> None:
        eff = SubscriptionService.get_effective_limits(db, business_id)
        if eff["status"] == "SUSPENDED":
            raise AuthorizationError("Subscription is SUSPENDED.")
        allowed = eff["limits"].get("allowed_features", [])
        if feature_name not in allowed:
            raise AuthorizationError(
                f"Feature '{feature_name}' is not included in plan '{eff['plan_code']}'."
            )
