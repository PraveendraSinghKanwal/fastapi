from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
from uuid import UUID

class BaseSchema(BaseModel):
    """Base schema with common configuration"""
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            UUID: lambda v: str(v)
        }

class BaseResponse(BaseSchema):
    """Base response schema"""
    id: UUID
    created_at: datetime
    updated_at: datetime

class PaginatedResponse(BaseModel):
    """Base paginated response schema"""
    items: list
    total: int
    page: int
    size: int
    pages: int
