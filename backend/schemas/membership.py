"""Business membership and RBAC schemas."""

from datetime import datetime
from pydantic import BaseModel, Field


class MemberInviteRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    role: str = Field(..., pattern="^(OWNER|ADMIN|ANALYST|VIEWER)$")


class MemberResponse(BaseModel):
    membership_id: str
    user_id: str
    email: str
    full_name: str
    role: str
    created_at: datetime
