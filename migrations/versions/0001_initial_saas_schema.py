"""Initial Zippto 2.0 multi-tenant SaaS & canonical retail schema.

Revision ID: 0001_initial_saas_schema
Revises:
Create Date: 2026-12-26
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_saas_schema"
down_revision = None
branch_labels = None
depends_on = None

TENANT_TABLES = [
    "business_configurations",
    "memberships",
    "column_mappings",
    "dataset_imports",
    "dataset_metadata",
    "stores",
    "products",
    "sales_transactions",
    "inventory_snapshots",
    "operating_costs",
]


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("user_id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "token_blocklist",
        sa.Column("jti", sa.String(64), primary_key=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "businesses",
        sa.Column("business_id", sa.String(36), primary_key=True),
        sa.Column("business_name", sa.String(255), nullable=False),
        sa.Column("business_type", sa.String(64), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("country", sa.String(64), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "business_configurations",
        sa.Column("config_id", sa.String(36), primary_key=True),
        sa.Column("business_id", sa.String(36), sa.ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("capability_profile", sa.JSON, nullable=False),
        sa.Column("schema_version", sa.String(16), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "memberships",
        sa.Column("membership_id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False),
        sa.Column("business_id", sa.String(36), sa.ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "business_id", name="uq_user_business_membership"),
    )
    op.create_index("ix_memberships_user_id", "memberships", ["user_id"])
    op.create_index("ix_memberships_business_id", "memberships", ["business_id"])

    op.create_table(
        "column_mappings",
        sa.Column("mapping_id", sa.String(36), primary_key=True),
        sa.Column("business_id", sa.String(36), sa.ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False),
        sa.Column("dataset_type", sa.String(64), nullable=False),
        sa.Column("mapping_json", sa.JSON, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("business_id", "dataset_type", name="uq_business_dataset_mapping"),
    )

    op.create_table(
        "dataset_imports",
        sa.Column("import_id", sa.String(36), primary_key=True),
        sa.Column("business_id", sa.String(36), sa.ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False),
        sa.Column("uploaded_by", sa.String(36), sa.ForeignKey("users.user_id"), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("stored_rel_path", sa.String(255), nullable=False),
        sa.Column("file_checksum", sa.String(64), nullable=False),
        sa.Column("file_size_bytes", sa.Integer, nullable=False),
        sa.Column("dataset_type", sa.String(64), nullable=False),
        sa.Column("mapping_config", sa.JSON, nullable=False),
        sa.Column("schema_version", sa.String(16), nullable=False),
        sa.Column("row_count", sa.Integer, nullable=False),
        sa.Column("accepted_rows", sa.Integer, nullable=False),
        sa.Column("rejected_rows", sa.Integer, nullable=False),
        sa.Column("validation_errors", sa.JSON, nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_dataset_imports_business_checksum", "dataset_imports", ["business_id", "file_checksum"])

    op.create_table(
        "dataset_metadata",
        sa.Column("dataset_id", sa.String(36), primary_key=True),
        sa.Column("business_id", sa.String(36), sa.ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False),
        sa.Column("import_id", sa.String(36), sa.ForeignKey("dataset_imports.import_id", ondelete="CASCADE"), nullable=False),
        sa.Column("dataset_type", sa.String(64), nullable=False),
        sa.Column("stored_rel_path", sa.String(255), nullable=False),
        sa.Column("row_count", sa.Integer, nullable=False),
        sa.Column("schema_version", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "audit_events",
        sa.Column("event_id", sa.String(36), primary_key=True),
        sa.Column("actor_user_id", sa.String(36), nullable=True),
        sa.Column("business_id", sa.String(36), nullable=True),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(64), nullable=True),
        sa.Column("metadata_json", sa.JSON, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "stores",
        sa.Column("store_id", sa.String(36), primary_key=True),
        sa.Column("business_id", sa.String(36), sa.ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False),
        sa.Column("store_name", sa.String(255), nullable=False),
        sa.Column("city", sa.String(128), nullable=False),
        sa.Column("store_type", sa.String(64), nullable=False),
        sa.Column("schema_version", sa.String(16), nullable=False),
    )

    op.create_table(
        "products",
        sa.Column("product_id", sa.String(36), primary_key=True),
        sa.Column("business_id", sa.String(36), sa.ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_name", sa.String(255), nullable=False),
        sa.Column("category", sa.String(128), nullable=False),
        sa.Column("unit_of_measure", sa.String(32), nullable=False),
        sa.Column("schema_version", sa.String(16), nullable=False),
    )

    op.create_table(
        "sales_transactions",
        sa.Column("transaction_id", sa.String(36), primary_key=True),
        sa.Column("business_id", sa.String(36), sa.ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False),
        sa.Column("store_id", sa.String(36), nullable=False),
        sa.Column("product_id", sa.String(36), nullable=True),
        sa.Column("transaction_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 4), nullable=False),
        sa.Column("gross_amount", sa.Numeric(14, 4), nullable=False),
        sa.Column("discount_amount", sa.Numeric(14, 4), nullable=False),
        sa.Column("net_amount", sa.Numeric(14, 4), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("import_id", sa.String(36), nullable=True),
        sa.Column("schema_version", sa.String(16), nullable=False),
    )

    op.create_table(
        "inventory_snapshots",
        sa.Column("snapshot_id", sa.String(36), primary_key=True),
        sa.Column("business_id", sa.String(36), sa.ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False),
        sa.Column("store_id", sa.String(36), nullable=False),
        sa.Column("product_id", sa.String(36), nullable=False),
        sa.Column("available_quantity", sa.Numeric(14, 4), nullable=False),
        sa.Column("snapshot_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("schema_version", sa.String(16), nullable=False),
    )

    op.create_table(
        "operating_costs",
        sa.Column("cost_id", sa.String(36), primary_key=True),
        sa.Column("business_id", sa.String(36), sa.ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False),
        sa.Column("store_id", sa.String(36), nullable=True),
        sa.Column("cost_category", sa.String(64), nullable=False),
        sa.Column("amount", sa.Numeric(14, 4), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("effective_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("schema_version", sa.String(16), nullable=False),
    )

    # Enable and FORCE PostgreSQL Row-Level Security when running on PostgreSQL
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for tbl in TENANT_TABLES:
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(f"ALTER TABLE {tbl} FORCE ROW LEVEL SECURITY;")
            if tbl == "memberships":
                op.execute(
                    f"CREATE POLICY tenant_isolation_{tbl} ON {tbl} "
                    f"USING (business_id = current_setting('app.current_business_id', true) "
                    f"OR user_id = current_setting('app.current_user_id', true));"
                )
            else:
                op.execute(
                    f"CREATE POLICY tenant_isolation_{tbl} ON {tbl} "
                    f"USING (business_id = current_setting('app.current_business_id', true));"
                )


def downgrade() -> None:
    for tbl in reversed([
        "operating_costs", "inventory_snapshots", "sales_transactions", "products", "stores",
        "audit_events", "dataset_metadata", "dataset_imports", "column_mappings",
        "memberships", "business_configurations", "businesses", "token_blocklist", "users",
    ]):
        op.drop_table(tbl)
