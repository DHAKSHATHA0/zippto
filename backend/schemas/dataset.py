"""Dataset import, validation, mapping, and preview schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class DatasetImportResponse(BaseModel):
    import_id: str
    business_id: str
    original_filename: str
    file_checksum: str
    file_size_bytes: int
    dataset_type: str
    mapping_config: Dict[str, str]
    schema_version: str
    row_count: int
    accepted_rows: int
    rejected_rows: int
    validation_errors: List[str]
    status: str
    created_at: datetime
    completed_at: Optional[datetime] = None


class DatasetPreviewResponse(BaseModel):
    import_id: str
    dataset_type: str
    columns: List[str]
    preview_rows: List[Dict[str, Any]]
    row_count: int
