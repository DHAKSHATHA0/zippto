"""Adapter connecting existing Zippto analytics engines to multi-tenant SaaS businesses."""

from typing import Dict
import duckdb
import pandas as pd
from sqlalchemy.orm import Session

from backend.core.exceptions import AuthorizationError, NotFoundError
from backend.core.permissions import Permission
from backend.core.tenant_context import TenantContext
from backend.database.repositories import TenantRepository
from backend.services.storage_service import StorageService
from config.settings import PROCESSED_DIR


class ExistingEngineAdapter:
    """
    Routes analytics strictly to the authorized tenant's data:
    - Demo tenant (`is_demo=True`): reads audited Zippto DuckDB warehouse (`zippto_analytics.duckdb`).
    - Regular tenant (`is_demo=False`): reads ONLY that tenant's isolated uploaded datasets
      using its own BusinessConfiguration capability profile, currency, and timezone.
    """

    @staticmethod
    def get_profit_summary(db: Session, ctx: TenantContext, storage: StorageService = None) -> Dict:
        ctx.assert_permission(Permission.VIEW_ANALYTICS)
        biz = TenantRepository.get_business_scoped(db, ctx.business_id)
        if biz is None:
            raise NotFoundError("Business not found.")
        cfg = TenantRepository.get_business_config(db, ctx.business_id)
        profile = cfg.capability_profile if cfg else {"gross_margin_rate": 0.25}

        if biz.is_demo:
            db_path = PROCESSED_DIR / "zippto_analytics.duckdb"
            if not db_path.exists():
                raise NotFoundError("Demo analytics DuckDB warehouse not found.")
            con = duckdb.connect(str(db_path), read_only=True)
            try:
                kpis = con.execute("SELECT * FROM v_executive_kpis").fetchdf().iloc[0].to_dict()
                nd = con.execute("SELECT * FROM v_night_day_comparison").fetchdf().to_dict(orient="records")
            finally:
                con.close()
            return {
                "business_id": biz.business_id,
                "business_name": biz.business_name,
                "is_demo": True,
                "currency": biz.currency,
                "timezone": biz.timezone,
                "capability_profile": profile,
                "data_source": "zippto_analytics.duckdb (Audited Demo)",
                "summary": {
                    "total_delivered_orders": int(kpis["total_delivered_orders_16w"]),
                    "orders_since_launch": int(kpis["orders_since_launch"]),
                    "net_gmv": float(kpis["net_gmv_since_launch_inr"]),
                    "contribution_margin": float(kpis["total_contribution_margin_since_launch_inr"]),
                    "night_day_breakdown": nd,
                },
            }

        # Non-demo tenant: strictly isolated DuckDB in-memory session over tenant's own files
        store = storage or StorageService()
        datasets = TenantRepository.list_datasets(db, ctx.business_id)
        sales_ds = [d for d in datasets if d.dataset_type == "sales_transactions"]
        cost_ds = [d for d in datasets if d.dataset_type == "operating_costs"]

        if not sales_ds:
            return {
                "business_id": biz.business_id,
                "business_name": biz.business_name,
                "is_demo": False,
                "currency": biz.currency,
                "timezone": biz.timezone,
                "capability_profile": profile,
                "data_source": "tenant_isolated_storage (no sales uploaded yet)",
                "summary": {
                    "total_orders": 0,
                    "gross_revenue": 0.0,
                    "net_revenue": 0.0,
                    "gross_profit": 0.0,
                    "operating_costs": 0.0,
                    "contribution_margin": 0.0,
                },
            }

        latest_sales = sales_ds[0]
        sales_path = store.resolve_tenant_file(ctx.business_id, latest_sales.stored_rel_path)
        sales_df = pd.read_csv(sales_path)

        gm_rate = float(profile.get("gross_margin_rate", 0.25))
        con = duckdb.connect(database=":memory:")
        try:
            con.register("tenant_sales", sales_df)
            agg = con.execute("""
                SELECT
                    COUNT(*) AS total_orders,
                    ROUND(COALESCE(SUM(gross_amount), 0), 2) AS gross_revenue,
                    ROUND(COALESCE(SUM(net_amount), 0), 2) AS net_revenue
                FROM tenant_sales
            """).fetchone()
        finally:
            con.close()

        op_cost_total = 0.0
        if cost_ds:
            cost_path = store.resolve_tenant_file(ctx.business_id, cost_ds[0].stored_rel_path)
            cost_df = pd.read_csv(cost_path)
            op_cost_total = round(float(pd.to_numeric(cost_df["amount"], errors="coerce").fillna(0.0).sum()), 2)

        net_rev = float(agg[2])
        gross_profit = round(net_rev * gm_rate, 2)
        cm = round(gross_profit - op_cost_total, 2)

        return {
            "business_id": biz.business_id,
            "business_name": biz.business_name,
            "is_demo": False,
            "currency": biz.currency,
            "timezone": biz.timezone,
            "capability_profile": profile,
            "data_source": f"tenant_isolated_storage ({latest_sales.dataset_id})",
            "summary": {
                "total_orders": int(agg[0]),
                "gross_revenue": float(agg[1]),
                "net_revenue": net_rev,
                "gross_profit": gross_profit,
                "operating_costs": op_cost_total,
                "contribution_margin": cm,
            },
        }
