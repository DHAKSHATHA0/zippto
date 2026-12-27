"""Add action_recommendations and action_audit_events tables.

Revision ID: 0002_action_recommendations
Revises: 0001_initial_saas_schema
Create Date: 2026-12-27
"""

from alembic import op
import sqlalchemy as sa

revision = "0002_action_recommendations"
down_revision = "0001_initial_saas_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "action_recommendations",
        sa.Column("recommendation_id", sa.String(36), primary_key=True),
        sa.Column("business_id", sa.String(36), sa.ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False),
        sa.Column("dedup_key", sa.String(128), nullable=False),
        sa.Column("source_intelligence", sa.String(64), nullable=False),
        sa.Column("action_type", sa.String(64), nullable=False),
        sa.Column("store_id", sa.String(64), nullable=True),
        sa.Column("product_id", sa.String(64), nullable=True),
        sa.Column("category", sa.String(128), nullable=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("problem_description", sa.Text, nullable=False),
        sa.Column("recommended_action", sa.Text, nullable=False),
        sa.Column("reason_evidence", sa.Text, nullable=False),
        sa.Column("baseline_metrics", sa.JSON, nullable=False),
        sa.Column("expected_financial_impact", sa.JSON, nullable=False),
        sa.Column("expected_operational_impact", sa.JSON, nullable=False),
        sa.Column("assumptions_methodology", sa.Text, nullable=False),
        sa.Column("confidence_score", sa.Numeric(5, 2), nullable=False),
        sa.Column("data_quality_indicator", sa.String(32), nullable=False),
        sa.Column("risk_level", sa.String(32), nullable=False),
        sa.Column("priority_score", sa.Numeric(6, 2), nullable=False),
        sa.Column("priority_factors", sa.JSON, nullable=False),
        sa.Column("simulation_result", sa.JSON, nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("assigned_to_user_id", sa.String(36), nullable=True),
        sa.Column("reviewed_by_user_id", sa.String(36), nullable=True),
        sa.Column("reviewer_comments", sa.Text, nullable=True),
        sa.Column("rejection_reason", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_action_rec_business_status", "action_recommendations", ["business_id", "status"])
    op.create_index("ix_action_rec_dedup", "action_recommendations", ["business_id", "dedup_key"])

    op.create_table(
        "action_audit_events",
        sa.Column("audit_id", sa.String(36), primary_key=True),
        sa.Column("business_id", sa.String(36), sa.ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False),
        sa.Column("recommendation_id", sa.String(36), sa.ForeignKey("action_recommendations.recommendation_id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_user_id", sa.String(36), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("from_status", sa.String(32), nullable=True),
        sa.Column("to_status", sa.String(32), nullable=True),
        sa.Column("comment", sa.Text, nullable=True),
        sa.Column("metadata_json", sa.JSON, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_action_audit_rec", "action_audit_events", ["business_id", "recommendation_id"])

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for tbl in ("action_recommendations", "action_audit_events"):
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(f"ALTER TABLE {tbl} FORCE ROW LEVEL SECURITY;")
            op.execute(
                f"CREATE POLICY tenant_isolation_{tbl} ON {tbl} "
                f"USING (business_id = current_setting('app.current_business_id', true));"
            )


def downgrade() -> None:
    op.drop_table("action_audit_events")
    op.drop_table("action_recommendations")
