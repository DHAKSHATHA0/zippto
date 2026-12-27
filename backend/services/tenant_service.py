"""Demo Zippto tenant seeding and tenant workspace utilities."""

from sqlalchemy.orm import Session

from backend.core.security import hash_password
from backend.database.models import Business
from backend.database.repositories import TenantRepository
from backend.services.business_service import BusinessService

DEMO_USER_EMAIL = "demo@zippto.ai"
DEMO_BUSINESS_NAME = "Zippto Night Owl (Demo Case Study)"


def ensure_demo_workspace(db: Session) -> Business:
    """
    Create or retrieve the isolated Zippto Night Owl demonstration business.
    Historical Zippto data is associated ONLY with this demo tenant.
    """
    demo_user = TenantRepository.get_user_by_email(db, DEMO_USER_EMAIL)
    if demo_user is None:
        from backend.database.models import User
        demo_user = User(
            email=DEMO_USER_EMAIL,
            full_name="Zippto Demo Analyst",
            password_hash=hash_password("ZipptoDemo#2026!"),
            is_active=True,
        )
        db.add(demo_user)
        db.flush()

    existing_list = TenantRepository.list_user_businesses(db, demo_user.user_id)
    for biz, _ in existing_list:
        if biz.is_demo:
            return biz

    biz, _ = BusinessService.create_business(
        db=db,
        owner_user_id=demo_user.user_id,
        business_name=DEMO_BUSINESS_NAME,
        business_type="Quick commerce",
        description="Audited 16-week Zippto Night Owl case study (Bengaluru, Mumbai, Gurugram, Hyderabad).",
        country="India",
        currency="INR",
        timezone="Asia/Kolkata",
        is_demo=True,
    )
    return biz
