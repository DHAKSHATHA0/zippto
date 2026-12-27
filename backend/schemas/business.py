"""Business workspace and configuration schemas."""

from datetime import datetime
from typing import Dict, Optional
from pydantic import BaseModel, Field


class BusinessCreateRequest(BaseModel):
    business_name: str = Field(..., min_length=2, max_length=255)
    business_type: str = Field(default="Grocery", max_length=64)
    description: Optional[str] = None
    country: str = Field(default="India", max_length=64)
    currency: str = Field(default="INR", max_length=8)
    timezone: str = Field(default="Asia/Kolkata", max_length=64)


class BusinessUpdateRequest(BaseModel):
    business_name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    business_type: Optional[str] = Field(default=None, max_length=64)
    description: Optional[str] = None
    currency: Optional[str] = Field(default=None, max_length=8)
    timezone: Optional[str] = Field(default=None, max_length=64)
    status: Optional[str] = Field(default=None, max_length=32)


class BusinessResponse(BaseModel):
    business_id: str
    business_name: str
    business_type: str
    description: Optional[str]
    country: str
    currency: str
    timezone: str
    is_demo: bool
    status: str
    role: Optional[str] = None
    capability_profile: Optional[Dict] = None
    created_at: datetime
    updated_at: datetime
