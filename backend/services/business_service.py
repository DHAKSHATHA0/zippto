"""Business workspace creation, configuration, and capability profiles."""

from typing import Dict, List
from sqlalchemy.orm import Session

from backend.core.exceptions import NotFoundError
from backend.core.permissions import Permission, Role
from backend.core.tenant_context import TenantContext
from backend.database.connection import set_db_tenant_context
from backend.database.models import Business, BusinessConfiguration, Membership
from backend.database.repositories import TenantRepository
from backend.services.storage_service import StorageService
from backend.services.subscription_service import SubscriptionService

DEFAULT_CAPABILITY_PROFILES: Dict[str, Dict] = {
    "Quick commerce": {
        "has_delivery": True,
        "has_riders": True,
        "has_night_store_cost": True,
        "has_inventory": True,
        "gross_margin_rate": 0.22,
    },
    "Grocery": {
        "has_delivery": True,
        "has_riders": True,
        "has_night_store_cost": False,
        "has_inventory": True,
        "gross_margin_rate": 0.22,
    },
    "Supermarket": {
        "has_delivery": False,
        "has_riders": False,
        "has_night_store_cost": False,
        "has_inventory": True,
        "has_wastage": True,
        "gross_margin_rate": 0.25,
    },
    "Convenience store": {
        "has_delivery": False,
        "has_riders": False,
        "has_night_store_cost": False,
        "has_inventory": True,
        "gross_margin_rate": 0.28,
    },
    "General retail": {
        "has_delivery": False,
        "has_riders": False,
        "has_night_store_cost": False,
        "has_inventory": True,
        "gross_margin_rate": 0.30,
    },
}


class BusinessService:
    @staticmethod
    def create_business(
        db: Session,
        owner_user_id: str,
        business_name: str,
        business_type: str = "Grocery",
        description: str = None,
        country: str = "India",
        currency: str = "INR",
        timezone: str = "Asia/Kolkata",
        is_demo: bool = False,
    ) -> tuple:
        biz = Business(
            business_name=business_name.strip(),
            business_type=business_type.strip(),
            description=description,
            country=country.strip(),
            currency=currency.strip().upper(),
            timezone=timezone.strip(),
            is_demo=is_demo,
            status="ACTIVE",
        )
        db.add(biz)
        db.flush()
        set_db_tenant_context(db, business_id=biz.business_id, user_id=owner_user_id)

        profile = DEFAULT_CAPABILITY_PROFILES.get(
            biz.business_type,
            DEFAULT_CAPABILITY_PROFILES["General retail"],
        )
        cfg = BusinessConfiguration(
            business_id=biz.business_id,
            capability_profile=dict(profile),
            schema_version="v1.0",
        )
        db.add(cfg)

        membership = Membership(
            user_id=owner_user_id,
            business_id=biz.business_id,
            role=Role.OWNER.value,
        )
        db.add(membership)

        # Provision isolated tenant storage directory
        StorageService().get_tenant_dir(biz.business_id)
        SubscriptionService.get_or_create_subscription(db, biz.business_id)

        TenantRepository.record_audit(
            db,
            action="BUSINESS_CREATED",
            actor_user_id=owner_user_id,
            business_id=biz.business_id,
            resource_id=biz.business_id,
            metadata={"business_name": biz.business_name, "business_type": biz.business_type},
        )
        db.commit()
        db.refresh(biz)
        db.refresh(cfg)
        return biz, cfg

    @staticmethod
    def list_user_businesses(db: Session, user_id: str) -> List[Dict]:
        rows = TenantRepository.list_user_businesses(db, user_id)
        out = []
        for biz, role in rows:
            cfg = TenantRepository.get_business_config(db, biz.business_id)
            out.append({
                "business": biz,
                "role": role,
                "capability_profile": cfg.capability_profile if cfg else {},
            })
        return out

    @staticmethod
    def update_business(db: Session, ctx: TenantContext, updates: dict) -> tuple:
        ctx.assert_permission(Permission.MANAGE_BUSINESS)
        biz = TenantRepository.get_business_scoped(db, ctx.business_id)
        if biz is None:
            raise NotFoundError("Business not found.")

        for field in ["business_name", "business_type", "description", "currency", "timezone", "status"]:
            if updates.get(field) is not None:
                setattr(biz, field, updates[field])

        TenantRepository.record_audit(
            db,
            action="BUSINESS_UPDATED",
            actor_user_id=ctx.user_id,
            business_id=ctx.business_id,
            resource_id=ctx.business_id,
            metadata={k: v for k, v in updates.items() if v is not None},
        )
        db.commit()
        db.refresh(biz)
        cfg = TenantRepository.get_business_config(db, ctx.business_id)
        return biz, cfg
