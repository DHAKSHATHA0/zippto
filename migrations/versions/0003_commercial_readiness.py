"""Add subscription plans, business subscriptions, usage records, and product usage telemetry.

Revision ID: 0003_commercial_readiness
Revises: 0002_action_recommendations
Create Date: 2026-12-27
"""

from alembic import op
import sqlalchemy as sa

revision = "0003_commercial_readiness"
down_revision = "0002_action_recommendations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "subscription_plans",
        sa.Column("plan_id", sa.String(36), primary_key=True),
        sa.Column("plan_code", sa.String(32), nullable=False, unique=True),
        sa.Column("plan_name", sa.String(64), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("limits_json", sa.JSON, nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_subscription_plans_code", "subscription_plans", ["plan_code"], unique=True)

    op.create_table(
        "business_subscriptions",
        sa.Column("subscription_id", sa.String(36), primary_key=True),
        sa.Column("business_id", sa.String(36), sa.ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_code", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("trial_ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("custom_limits_override", sa.JSON, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("business_id", name="uq_business_subscription"),
    )
    op.create_index("ix_business_subscriptions_business_id", "business_subscriptions", ["business_id"])

    op.create_table(
        "usage_records",
        sa.Column("usage_id", sa.String(36), primary_key=True),
        sa.Column("business_id", sa.String(36), sa.ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False),
        sa.Column("period_ym", sa.String(7), nullable=False),
        sa.Column("imported_rows", sa.Integer, nullable=False, server_default="0"),
        sa.Column("api_calls", sa.Integer, nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("business_id", "period_ym", name="uq_business_usage_period"),
    )
    op.create_index("ix_usage_business_period", "usage_records", ["business_id", "period_ym"])

    op.create_table(
        "product_usage_events",
        sa.Column("event_id", sa.String(36), primary_key=True),
        sa.Column("business_id", sa.String(36), nullable=True),
        sa.Column("user_id", sa.String(36), nullable=True),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("feature_name", sa.String(64), nullable=False),
        sa.Column("status_code", sa.Integer, nullable=True),
        sa.Column("latency_ms", sa.Numeric(10, 2), nullable=True),
        sa.Column("metadata_json", sa.JSON, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_product_usage_biz_time", "product_usage_events", ["business_id", "created_at"])

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for tbl in ("business_subscriptions", "usage_records"):
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(f"ALTER TABLE {tbl} FORCE ROW LEVEL SECURITY;")
            op.execute(
                f"""
                CREATE POLICY tenant_isolation_{tbl} ON {tbl}
                USING (business_id = current_setting('app.current_business_id', true))
                WITH CHECK (business_id = current_setting('app.current_business_id', true));
                """
            )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for tbl in ("usage_records", "business_subscriptions"):
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")
    op.drop_table("product_usage_events")
    op.drop_table("usage_records")
    op.drop_table("business_subscriptions")
    op.drop_table("subscription_plans")
