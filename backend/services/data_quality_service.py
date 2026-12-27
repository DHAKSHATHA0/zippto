"""Tenant-scoped Data Quality & Intelligence Readiness assessment service."""

from datetime import datetime, timezone
from typing import Any, Dict, List
import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.database.models import Store
from backend.database.repositories import TenantRepository
from backend.services.storage_service import StorageService


class DataQualityService:
    @staticmethod
    def assess_business(db: Session, business_id: str, is_demo: bool = False) -> Dict[str, Any]:
        imports = TenantRepository.list_imports(db, business_id)
        datasets = TenantRepository.list_datasets(db, business_id)
        store_count = int(db.scalar(select(func.count()).select_from(Store).where(Store.business_id == business_id)) or 0)

        by_type: Dict[str, int] = {}
        latest_ts = None
        for d in datasets:
            by_type[d.dataset_type] = by_type.get(d.dataset_type, 0) + int(d.row_count or 0)
            if latest_ts is None or (d.created_at and d.created_at > latest_ts):
                latest_ts = d.created_at

        failed_imports = [i for i in imports if i.status == "FAILED"]
        completed_imports = [i for i in imports if i.status == "COMPLETED"]
        total_rejected_rows = sum(int(i.rejected_rows or 0) for i in imports)
        total_accepted_rows = sum(int(i.accepted_rows or 0) for i in completed_imports)

        # Inspect latest canonical CSVs for missing costs / store mappings / invalid dates
        missing_product_costs = 0
        missing_store_mappings = 0
        invalid_dates_count = 0
        store_service = StorageService()
        registered_store_ids = {
            s.store_id for s in db.scalars(select(Store).where(Store.business_id == business_id)).all()
        }

        for d in datasets:
            try:
                p = store_service.resolve_tenant_file(business_id, d.stored_rel_path)
                if not p.exists():
                    continue
                df = pd.read_csv(p, nrows=5000)
                if d.dataset_type == "products" and "unit_cost" in df.columns:
                    missing_product_costs += int(pd.to_numeric(df["unit_cost"], errors="coerce").isna().sum())
                elif d.dataset_type == "products" and "unit_cost" not in df.columns:
                    missing_product_costs += int(len(df))
                if d.dataset_type == "sales_transactions":
                    if "transaction_timestamp" in df.columns:
                        invalid_dates_count += int(pd.to_datetime(df["transaction_timestamp"], errors="coerce").isna().sum())
                    if registered_store_ids and "store_id" in df.columns:
                        unmapped = ~df["store_id"].astype(str).isin(registered_store_ids)
                        missing_store_mappings += int(unmapped.sum())
            except Exception:
                continue

        sales_rows = by_type.get("sales_transactions", 0)
        product_rows = by_type.get("products", 0)
        inventory_rows = by_type.get("inventory", 0)
        purchase_cost_rows = by_type.get("purchase_costs", 0)
        operating_cost_rows = by_type.get("operating_costs", 0)
        returns_rows = by_type.get("returns", 0)

        if is_demo:
            readiness = {
                "profitability": {"ready": True, "reason": "Demo workspace backed by audited Zippto DuckDB warehouse."},
                "profit_leak_radar": {"ready": True, "reason": "Demo workspace ready."},
                "demand_intelligence": {"ready": True, "reason": "16-week historical demand available."},
                "stockout_risk": {"ready": True, "reason": "Demo inventory & demand signals available."},
                "ai_action_agent": {"ready": True, "reason": "All demo intelligence engines available."},
            }
        else:
            readiness = {
                "profitability": {
                    "ready": sales_rows > 0,
                    "reason": "Ready" if sales_rows > 0 else "Blocked: Upload `sales_transactions` CSV first.",
                },
                "profit_leak_radar": {
                    "ready": sales_rows > 0 and (product_rows > 0 or purchase_cost_rows > 0),
                    "reason": (
                        "Ready"
                        if sales_rows > 0 and (product_rows > 0 or purchase_cost_rows > 0)
                        else "Blocked: Requires `sales_transactions` plus `products` or `purchase_costs`."
                    ),
                },
                "demand_intelligence": {
                    "ready": sales_rows >= 14,
                    "reason": (
                        "Ready"
                        if sales_rows >= 14
                        else f"Blocked: Need at least 14 sales records for demand baselines (found {sales_rows})."
                    ),
                },
                "stockout_risk": {
                    "ready": sales_rows > 0 and inventory_rows > 0,
                    "reason": (
                        "Ready"
                        if sales_rows > 0 and inventory_rows > 0
                        else "Blocked: Requires both `sales_transactions` and `inventory` snapshots."
                    ),
                },
                "ai_action_agent": {
                    "ready": sales_rows > 0,
                    "reason": "Ready" if sales_rows > 0 else "Blocked: Upload `sales_transactions` to generate actions.",
                },
            }

        freshness_hours = None
        if latest_ts is not None:
            ts_aware = latest_ts if latest_ts.tzinfo else latest_ts.replace(tzinfo=timezone.utc)
            freshness_hours = round((datetime.now(timezone.utc) - ts_aware).total_seconds() / 3600.0, 2)

        warnings: List[str] = []
        if not is_demo and store_count == 0 and by_type.get("stores", 0) == 0:
            warnings.append("No stores configured yet. Add stores in Business Settings or import a `stores` CSV.")
        if missing_product_costs > 0:
            warnings.append(f"{missing_product_costs} product rows are missing `unit_cost`; gross profit will be incomplete.")
        if missing_store_mappings > 0:
            warnings.append(f"{missing_store_mappings} sales rows reference unmapped `store_id` values.")
        if invalid_dates_count > 0:
            warnings.append(f"{invalid_dates_count} sales rows contain invalid timestamps.")
        if failed_imports:
            warnings.append(f"{len(failed_imports)} import job(s) failed validation and require review.")

        return {
            "business_id": business_id,
            "is_demo": is_demo,
            "configured_stores": store_count,
            "total_imports": len(imports),
            "completed_imports": len(completed_imports),
            "failed_imports": len(failed_imports),
            "accepted_rows": total_accepted_rows,
            "rejected_or_duplicate_rows": total_rejected_rows,
            "record_counts_by_type": {
                "sales_transactions": sales_rows,
                "products": product_rows,
                "stores": by_type.get("stores", 0),
                "inventory": inventory_rows,
                "purchase_costs": purchase_cost_rows,
                "operating_costs": operating_cost_rows,
                "returns": returns_rows,
            },
            "quality_checks": {
                "missing_product_costs": missing_product_costs,
                "missing_store_mappings": missing_store_mappings,
                "invalid_dates": invalid_dates_count,
                "missing_inventory_data": inventory_rows == 0 and not is_demo,
            },
            "data_freshness_hours": freshness_hours,
            "feature_readiness": readiness,
            "warnings": warnings,
        }
