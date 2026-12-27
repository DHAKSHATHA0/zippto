"""Tenant-isolated data adapter for Phase 12.1 Profitability Metrics Engine."""

from typing import Dict, Optional, Tuple
import pandas as pd
from sqlalchemy.orm import Session

from backend.core.exceptions import NotFoundError
from backend.core.permissions import Permission
from backend.core.tenant_context import TenantContext
from backend.database.repositories import TenantRepository
from backend.services.storage_service import StorageService
from config.settings import PROCESSED_DIR, RAW_FILES
from src.profit_intelligence.metric_registry import resolve_capability_profile


def load_tenant_financial_frames(
    db: Session,
    ctx: TenantContext,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    store_id: Optional[str] = None,
    category: Optional[str] = None,
    storage: Optional[StorageService] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict, str, str]:
    """
    Load authorized tenant's (tx_df, op_cost_df, capability_profile, currency, timezone).
    - Demo tenant (`is_demo=True`): loads audited Zippto `order_economics.csv` & `store_night_costs.csv`.
    - Regular tenant (`is_demo=False`): loads ONLY isolated `storage/tenant_data/{business_id}/` files.
    """
    ctx.assert_permission(Permission.VIEW_ANALYTICS)
    biz = TenantRepository.get_business_scoped(db, ctx.business_id)
    if biz is None:
        raise NotFoundError("Business not found.")
    cfg = TenantRepository.get_business_config(db, ctx.business_id)
    profile = resolve_capability_profile(biz.business_type, cfg.capability_profile if cfg else None)

    if biz.is_demo:
        oe = pd.read_csv(PROCESSED_DIR / "order_economics.csv")
        sn = pd.read_csv(PROCESSED_DIR / "store_night_costs.csv")
        stores = pd.read_csv(RAW_FILES["stores"])

        tx = pd.DataFrame({
            "transaction_id": oe["order_id"],
            "store_id": oe["store_id"],
            "store_name": oe["store_id"],
            "city": oe["city"],
            "product_id": "ZIPPTO_BASKET",
            "product_name": oe["day_night"] + " Basket",
            "category": oe["day_night"],
            "transaction_timestamp": oe["order_date"],
            "quantity": 1,
            "gross_amount": oe["gmv"],
            "discount_amount": oe["discount"],
            "refund_amount": oe["refunded_gmv_inr"],
            # Implied COGS = 78% of (GMV - Discount - Refund) so Gross Profit = exact 22% goods margin!
            "unit_cost": (0.78 * (oe["gmv"] - oe["discount"] - oe["refunded_gmv_inr"])).round(4),
            "delivery_fee": oe["delivery_fee_contribution"],
            "rider_cost": oe["rider_cost"],
            "packaging_cost": oe["packaging_cost"],
            "currency": "INR",
            "timezone": "Asia/Kolkata",
            "is_since_launch": oe["is_since_launch"],
            "is_night": oe["is_night"],
        })
        op_costs = pd.DataFrame({
            "store_id": sn["store_id"],
            "cost_category": "night_store",
            "cost_type": "FIXED",
            "amount": sn["store_night_cost_inr"],
            "effective_date": sn["order_date"],
        })
    else:
        store = storage or StorageService()
        datasets = TenantRepository.list_datasets(db, ctx.business_id)
        sales_ds = [d for d in datasets if d.dataset_type == "sales_transactions"]
        cost_ds = [d for d in datasets if d.dataset_type == "operating_costs"]
        prod_ds = [d for d in datasets if d.dataset_type == "products"]
        store_ds = [d for d in datasets if d.dataset_type == "stores"]

        if sales_ds:
            tx = pd.read_csv(store.resolve_tenant_file(ctx.business_id, sales_ds[0].stored_rel_path))
            tx["currency"] = tx.get("currency", biz.currency)
            tx["timezone"] = tx.get("timezone", biz.timezone)
            if prod_ds and "product_id" in tx.columns:
                prods = pd.read_csv(store.resolve_tenant_file(ctx.business_id, prod_ds[0].stored_rel_path))
                tx = tx.merge(prods[[c for c in ["product_id", "product_name", "category", "unit_cost"] if c in prods.columns]], on="product_id", how="left", suffixes=("", "_prod"))
            if store_ds and "store_id" in tx.columns:
                sts = pd.read_csv(store.resolve_tenant_file(ctx.business_id, store_ds[0].stored_rel_path))
                tx = tx.merge(sts[[c for c in ["store_id", "store_name", "city"] if c in sts.columns]], on="store_id", how="left")
        else:
            tx = pd.DataFrame()

        if cost_ds:
            op_costs = pd.read_csv(store.resolve_tenant_file(ctx.business_id, cost_ds[0].stored_rel_path))
        else:
            op_costs = pd.DataFrame()

    # Apply optional filters (normalize timestamps for tz-safe date comparison)
    if not tx.empty:
        if (start_date or end_date) and "transaction_timestamp" in tx.columns:
            ts_cmp = pd.to_datetime(tx["transaction_timestamp"], utc=True, errors="coerce").dt.tz_localize(None)
            if start_date:
                tx = tx[ts_cmp >= pd.to_datetime(start_date)]
                ts_cmp = ts_cmp.loc[tx.index]
            if end_date:
                tx = tx[ts_cmp <= pd.to_datetime(end_date) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)]
        if store_id and "store_id" in tx.columns:
            tx = tx[tx["store_id"] == store_id]
        if category and "category" in tx.columns:
            tx = tx[tx["category"] == category]

    if not op_costs.empty:
        if (start_date or end_date) and "effective_date" in op_costs.columns:
            cs_cmp = pd.to_datetime(op_costs["effective_date"], utc=True, errors="coerce").dt.tz_localize(None)
            if start_date:
                op_costs = op_costs[cs_cmp >= pd.to_datetime(start_date)]
                cs_cmp = cs_cmp.loc[op_costs.index]
            if end_date:
                op_costs = op_costs[cs_cmp <= pd.to_datetime(end_date) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)]
        if store_id and "store_id" in op_costs.columns:
            op_costs = op_costs[op_costs["store_id"] == store_id]

    return tx.reset_index(drop=True), op_costs.reset_index(drop=True), profile, biz.currency, biz.timezone
