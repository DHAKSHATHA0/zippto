"""Real PostgreSQL & Row-Level Security (RLS) integration verification.

Runs automatically when ZIPPTO_TEST_PG_URL is set (e.g. postgresql+psycopg2://zippto_app:...@localhost:5432/zippto_saas_test).
"""

import os
import uuid
import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from backend.database.connection import set_db_tenant_context
from backend.database.models import Business, BusinessSubscription, Store, User
from backend.core.security import hash_password

PG_URL = os.environ.get("ZIPPTO_TEST_PG_URL")


@pytest.mark.skipif(not PG_URL, reason="ZIPPTO_TEST_PG_URL not set; skipping live PostgreSQL RLS integration test.")
def test_postgres_restricted_role_rls_and_pool_reuse():
    engine = create_engine(PG_URL, pool_size=1, max_overflow=0, future=True)

    @event.listens_for(engine, "checkin")
    def _reset_guc(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("RESET app.current_business_id; RESET app.current_user_id;")
        cur.close()
        dbapi_conn.commit()

    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with SessionLocal() as db:
        # 1. Verify current role is NOT superuser and does NOT have BYPASSRLS
        role_row = db.execute(
            text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
        ).first()
        assert role_row is not None
        assert role_row[0] is False, "Application role must NOT be a superuser"
        assert role_row[1] is False, "Application role must NOT have BYPASSRLS"

        # 2. Verify FORCE ROW LEVEL SECURITY on tenant tables
        rls_rows = db.execute(
            text(
                "SELECT relname, relrowsecurity, relforcerowsecurity "
                "FROM pg_class WHERE relname IN ('stores', 'business_subscriptions', 'usage_records', 'action_recommendations')"
            )
        ).all()
        assert len(rls_rows) == 4
        for tbl, rls_on, force_rls in rls_rows:
            assert rls_on is True, f"RLS not enabled on {tbl}"
            assert force_rls is True, f"FORCE RLS not enabled on {tbl}"

        # 3. Create two tenants and verify pooled connection isolation
        u = User(email=f"pg_rls_{uuid.uuid4().hex[:8]}@zippto.test", full_name="PG Owner", password_hash=hash_password("StrongPass123!"))
        db.add(u)
        db.flush()

        b_a = Business(business_name="PG Tenant A", business_type="Grocery")
        b_b = Business(business_name="PG Tenant B", business_type="Supermarket")
        db.add_all([b_a, b_b])
        db.flush()

        set_db_tenant_context(db, business_id=b_a.business_id, user_id=u.user_id)
        db.add(Store(business_id=b_a.business_id, store_name="Tenant A Store", city="Bengaluru"))
        db.add(BusinessSubscription(business_id=b_a.business_id, plan_code="STARTER", status="TRIAL"))
        db.commit()
        bid_a = b_a.business_id
        bid_b = b_b.business_id
        uid = u.user_id

    # Same single pooled connection checked out for Tenant B: must see 0 stores & 0 subscriptions from Tenant A
    with SessionLocal() as db2:
        set_db_tenant_context(db2, business_id=bid_b, user_id=uid)
        stores_visible = db2.execute(text("SELECT store_name FROM stores")).all()
        subs_visible = db2.execute(text("SELECT plan_code FROM business_subscriptions")).all()
        assert stores_visible == []
        assert subs_visible == []

        # Re-query as Tenant A: must see Tenant A's store
        set_db_tenant_context(db2, business_id=bid_a, user_id=uid)
        stores_a = db2.execute(text("SELECT store_name FROM stores")).all()
        assert [r[0] for r in stores_a] == ["Tenant A Store"]
        db2.commit()

    engine.dispose()
