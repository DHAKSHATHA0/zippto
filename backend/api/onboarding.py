"""Data onboarding endpoints under /api/v1/businesses/{business_id}/imports."""

import json
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from backend.api.dependencies import get_tenant_context
from backend.core.exceptions import NotFoundError, ValidationError
from backend.core.permissions import Permission
from backend.core.tenant_context import TenantContext
from backend.database.connection import get_db
from backend.database.repositories import TenantRepository
from backend.schemas.dataset import DatasetImportResponse, DatasetPreviewResponse
from backend.services.onboarding_service import OnboardingService

router = APIRouter(prefix="/businesses/{business_id}/imports", tags=["Data Onboarding"])


def _imp_dto(imp) -> DatasetImportResponse:
    return DatasetImportResponse(
        import_id=imp.import_id,
        business_id=imp.business_id,
        original_filename=imp.original_filename,
        file_checksum=imp.file_checksum,
        file_size_bytes=imp.file_size_bytes,
        dataset_type=imp.dataset_type,
        mapping_config=imp.mapping_config or {},
        schema_version=imp.schema_version,
        row_count=imp.row_count,
        accepted_rows=imp.accepted_rows,
        rejected_rows=imp.rejected_rows,
        validation_errors=imp.validation_errors or [],
        status=imp.status,
        created_at=imp.created_at,
        completed_at=imp.completed_at,
    )


@router.post("/inspect")
async def inspect_csv_structure(
    dataset_type: str = Form(...),
    file: UploadFile = File(...),
    ctx: TenantContext = Depends(get_tenant_context),
):
    ctx.assert_permission(Permission.UPLOAD_DATASET)
    if not (file.filename or "").lower().endswith(".csv"):
        raise ValidationError("Only .csv files are supported.")
    content = await file.read()
    return OnboardingService.inspect_csv(dataset_type=dataset_type, content=content)


@router.post("", response_model=DatasetImportResponse, status_code=status.HTTP_201_CREATED)
async def upload_and_import_csv(
    dataset_type: str = Form(...),
    mapping_config: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    parsed_map = {}
    if mapping_config:
        try:
            parsed_map = json.loads(mapping_config)
        except json.JSONDecodeError as exc:
            raise ValidationError("Invalid JSON in mapping_config.") from exc

    content = await file.read()
    imp = OnboardingService.create_and_process_import(
        db=db,
        ctx=ctx,
        dataset_type=dataset_type,
        original_filename=file.filename or "upload.csv",
        content=content,
        mapping_config=parsed_map,
    )
    return _imp_dto(imp)


@router.get("", response_model=List[DatasetImportResponse])
def list_imports(ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    ctx.assert_permission(Permission.VIEW_ANALYTICS)
    return [_imp_dto(i) for i in TenantRepository.list_imports(db, ctx.business_id)]


@router.get("/{import_id}", response_model=DatasetImportResponse)
def get_import(import_id: str, ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    ctx.assert_permission(Permission.VIEW_ANALYTICS)
    imp = TenantRepository.get_import_scoped(db, ctx.business_id, import_id)
    if imp is None:
        raise NotFoundError("Import job not found.")
    return _imp_dto(imp)


@router.get("/{import_id}/preview", response_model=DatasetPreviewResponse)
def preview_import(import_id: str, ctx: TenantContext = Depends(get_tenant_context), db: Session = Depends(get_db)):
    return OnboardingService.get_preview(db, ctx, import_id)
