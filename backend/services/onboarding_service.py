"""CSV data onboarding, schema mapping, validation, and import lifecycle service."""

import io
from datetime import datetime, timezone
from typing import Dict, List, Optional
import pandas as pd
from sqlalchemy.orm import Session

from backend.core.exceptions import ConflictError, NotFoundError, ValidationError
from backend.core.permissions import Permission
from backend.core.tenant_context import TenantContext
from backend.database.models import ColumnMapping, DatasetImport, DatasetMetadata
from backend.database.repositories import TenantRepository
from backend.services.product_analytics_service import ProductAnalyticsService
from backend.services.storage_service import StorageService
from backend.services.subscription_service import SubscriptionService

CANONICAL_SCHEMAS: Dict[str, Dict] = {
    "sales_transactions": {
        "required": ["transaction_id", "store_id", "transaction_timestamp", "gross_amount", "net_amount"],
        "numeric": ["quantity", "gross_amount", "discount_amount", "net_amount", "unit_price"],
        "timestamp": ["transaction_timestamp"],
    },
    "products": {
        "required": ["product_id", "product_name", "category"],
        "numeric": ["unit_cost", "selling_price"],
        "timestamp": [],
    },
    "stores": {
        "required": ["store_id", "store_name", "city"],
        "numeric": [],
        "timestamp": [],
    },
    "inventory": {
        "required": ["store_id", "product_id", "available_quantity", "snapshot_timestamp"],
        "numeric": ["available_quantity", "reserved_quantity", "safety_stock"],
        "timestamp": ["snapshot_timestamp"],
    },
    "purchase_costs": {
        "required": ["product_id", "supplier_id", "unit_cost", "effective_date"],
        "numeric": ["unit_cost", "lead_time_days"],
        "timestamp": ["effective_date"],
    },
    "operating_costs": {
        "required": ["cost_category", "amount", "effective_date"],
        "numeric": ["amount"],
        "timestamp": ["effective_date"],
    },
    "returns": {
        "required": ["return_id", "transaction_id", "return_amount", "return_timestamp"],
        "numeric": ["return_amount", "returned_quantity"],
        "timestamp": ["return_timestamp"],
    },
}

_COLUMN_ALIASES: Dict[str, str] = {
    "order_id": "transaction_id",
    "txn_id": "transaction_id",
    "order_timestamp": "transaction_timestamp",
    "created_at": "transaction_timestamp",
    "order_date": "transaction_timestamp",
    "gmv": "gross_amount",
    "total_amount": "gross_amount",
    "net_gmv": "net_amount",
    "final_amount": "net_amount",
    "sku_id": "product_id",
    "sku": "product_id",
    "item_name": "product_name",
    "cost_price": "unit_cost",
    "qty": "available_quantity",
    "stock_on_hand": "available_quantity",
    "warehouse_id": "store_id",
    "branch_id": "store_id",
}


class OnboardingService:
    @staticmethod
    def _decode_csv(content: bytes) -> pd.DataFrame:
        text = None
        for enc in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                text = content.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise ValidationError("Unable to decode CSV file; please upload UTF-8 or Latin-1 CSV.")
        try:
            df = pd.read_csv(io.StringIO(text))
        except Exception as exc:
            raise ValidationError(f"Invalid CSV format: {exc}") from exc
        if df.empty or len(df.columns) == 0:
            raise ValidationError("Uploaded CSV contains no data rows or columns.")
        return df

    @staticmethod
    def inspect_csv(dataset_type: str, content: bytes, sample_limit: int = 10) -> Dict:
        """Inspect uploaded CSV structure, suggest canonical column mappings, and preview sample rows."""
        if dataset_type not in CANONICAL_SCHEMAS:
            raise ValidationError(f"Unsupported dataset_type '{dataset_type}'. Supported: {list(CANONICAL_SCHEMAS.keys())}")
        df = OnboardingService._decode_csv(content)
        detected_cols = [str(c) for c in df.columns]
        spec = CANONICAL_SCHEMAS[dataset_type]
        canonical_targets = set(spec["required"] + spec["numeric"] + spec["timestamp"])

        suggested_mapping: Dict[str, str] = {}
        for col in detected_cols:
            norm = col.strip().lower().replace(" ", "_")
            if norm in canonical_targets and col != norm:
                suggested_mapping[col] = norm
            elif norm in _COLUMN_ALIASES and _COLUMN_ALIASES[norm] in canonical_targets:
                suggested_mapping[col] = _COLUMN_ALIASES[norm]

        mapped_cols = {suggested_mapping.get(c, c) for c in detected_cols}
        missing_required = [r for r in spec["required"] if r not in mapped_cols]
        return {
            "dataset_type": dataset_type,
            "row_count": int(len(df)),
            "detected_columns": detected_cols,
            "required_columns": spec["required"],
            "suggested_mapping": suggested_mapping,
            "missing_required_after_suggestion": missing_required,
            "sample_rows": df.head(sample_limit).fillna("").to_dict(orient="records"),
        }

    @staticmethod
    def create_and_process_import(
        db: Session,
        ctx: TenantContext,
        dataset_type: str,
        original_filename: str,
        content: bytes,
        mapping_config: Optional[Dict[str, str]] = None,
        storage: Optional[StorageService] = None,
    ) -> DatasetImport:
        ctx.assert_permission(Permission.UPLOAD_DATASET)
        if dataset_type not in CANONICAL_SCHEMAS:
            raise ValidationError(f"Unsupported dataset_type '{dataset_type}'. Supported: {list(CANONICAL_SCHEMAS.keys())}")

        if not original_filename.lower().endswith(".csv"):
            raise ValidationError("Only .csv files are supported in this onboarding release.")

        store = storage or StorageService()
        rel_key, checksum, size_bytes = store.save_csv_bytes(ctx.business_id, content)

        # Duplicate import check (idempotency guard)
        dup = TenantRepository.find_completed_import_by_checksum(db, ctx.business_id, checksum, dataset_type)
        if dup is not None:
            raise ConflictError(f"Duplicate file import detected (already imported as '{dup.import_id}').")

        # Load saved mapping if none provided
        effective_mapping = dict(mapping_config or {})
        if not effective_mapping:
            saved_map = TenantRepository.get_column_mapping(db, ctx.business_id, dataset_type)
            if saved_map:
                effective_mapping = dict(saved_map.mapping_json)

        imp = DatasetImport(
            business_id=ctx.business_id,
            uploaded_by=ctx.user_id,
            original_filename=original_filename[:255],
            stored_rel_path=rel_key,
            file_checksum=checksum,
            file_size_bytes=size_bytes,
            dataset_type=dataset_type,
            mapping_config=effective_mapping,
            schema_version="v1.0",
            status="UPLOADED",
        )
        db.add(imp)
        db.flush()

        TenantRepository.record_audit(
            db, action="DATASET_UPLOADED", actor_user_id=ctx.user_id, business_id=ctx.business_id,
            resource_id=imp.import_id, metadata={"dataset_type": dataset_type, "size_bytes": size_bytes},
        )

        # Transition: UPLOADED -> VALIDATING
        imp.status = "VALIDATING"
        errors: List[str] = []
        try:
            df = OnboardingService._decode_csv(content)
            if effective_mapping:
                df = df.rename(columns=effective_mapping)

            spec = CANONICAL_SCHEMAS[dataset_type]
            missing_cols = [c for c in spec["required"] if c not in df.columns]
            if missing_cols:
                errors.append(f"Missing required canonical columns: {missing_cols}")

            for num_col in spec["numeric"]:
                if num_col in df.columns:
                    coerced = pd.to_numeric(df[num_col], errors="coerce")
                    bad_n = int(coerced.isna().sum() - df[num_col].isna().sum())
                    if bad_n > 0:
                        errors.append(f"Column '{num_col}' has {bad_n} non-numeric values.")

            for ts_col in spec["timestamp"]:
                if ts_col in df.columns:
                    coerced_ts = pd.to_datetime(df[ts_col], errors="coerce")
                    bad_ts = int(coerced_ts.isna().sum())
                    if bad_ts > 0:
                        errors.append(f"Column '{ts_col}' has {bad_ts} invalid timestamps.")

            dup_rows = int(df.duplicated().sum())
            imp.row_count = int(len(df))

            if errors:
                imp.status = "FAILED"
                imp.accepted_rows = 0
                imp.rejected_rows = int(len(df))
                imp.validation_errors = errors
            else:
                imp.status = "VALIDATED"
                # Save reusable mapping if provided
                if effective_mapping:
                    existing_map = TenantRepository.get_column_mapping(db, ctx.business_id, dataset_type)
                    if existing_map:
                        existing_map.mapping_json = effective_mapping
                    else:
                        db.add(ColumnMapping(
                            business_id=ctx.business_id,
                            dataset_type=dataset_type,
                            mapping_json=effective_mapping,
                        ))

                imp.status = "IMPORTING"
                clean_df = df.drop_duplicates().copy()
                SubscriptionService.check_and_record_import_rows(db, ctx.business_id, int(len(clean_df)))
                # Write standardized canonical CSV alongside raw file inside isolated tenant dir
                canonical_rel = rel_key.replace(".csv", "_canonical.csv")
                canonical_path = store.resolve_tenant_file(ctx.business_id, canonical_rel)
                clean_df.to_csv(canonical_path, index=False)

                imp.accepted_rows = int(len(clean_df))
                imp.rejected_rows = dup_rows
                imp.validation_errors = [f"Removed {dup_rows} exact duplicate rows."] if dup_rows > 0 else []
                imp.status = "COMPLETED"
                imp.completed_at = datetime.now(timezone.utc)

                db.add(DatasetMetadata(
                    business_id=ctx.business_id,
                    import_id=imp.import_id,
                    dataset_type=dataset_type,
                    stored_rel_path=canonical_rel,
                    row_count=int(len(clean_df)),
                    schema_version="v1.0",
                ))
                TenantRepository.record_audit(
                    db, action="DATASET_IMPORTED", actor_user_id=ctx.user_id, business_id=ctx.business_id,
                    resource_id=imp.import_id, metadata={"accepted_rows": imp.accepted_rows, "rejected_rows": imp.rejected_rows},
                )
                ProductAnalyticsService.record_event(
                    db,
                    event_type="DATASET_IMPORT_COMPLETED",
                    feature_name="data_onboarding",
                    business_id=ctx.business_id,
                    user_id=ctx.user_id,
                    status_code=201,
                    metadata={"dataset_type": dataset_type, "accepted_rows": imp.accepted_rows},
                )
        except ValidationError as exc:
            imp.status = "FAILED"
            imp.validation_errors = [exc.detail]
            ProductAnalyticsService.record_event(
                db,
                event_type="DATASET_IMPORT_FAILED",
                feature_name="data_onboarding",
                business_id=ctx.business_id,
                user_id=ctx.user_id,
                status_code=422,
            )

        db.commit()
        db.refresh(imp)
        return imp

    @staticmethod
    def get_preview(
        db: Session,
        ctx: TenantContext,
        import_id: str,
        limit: int = 20,
        storage: Optional[StorageService] = None,
    ) -> Dict:
        ctx.assert_permission(Permission.VIEW_ANALYTICS)
        imp = TenantRepository.get_import_scoped(db, ctx.business_id, import_id)
        if imp is None:
            raise NotFoundError("Import job not found for this business.")

        store = storage or StorageService()
        path = store.resolve_tenant_file(ctx.business_id, imp.stored_rel_path)
        if not path.exists():
            raise NotFoundError("Stored dataset file is missing.")

        df = pd.read_csv(path, nrows=limit)
        if imp.mapping_config:
            df = df.rename(columns=imp.mapping_config)
        return {
            "import_id": imp.import_id,
            "dataset_type": imp.dataset_type,
            "columns": list(df.columns),
            "preview_rows": df.fillna("").to_dict(orient="records"),
            "row_count": imp.row_count,
        }
