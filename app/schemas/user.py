from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from uuid import UUID
from datetime import datetime
from app.schemas.base import BaseResponse

class UserBase(BaseModel):
    """Base user schema"""
    email: EmailStr = Field(..., description="User email address")
    username: str = Field(..., description="Username")
    full_name: Optional[str] = Field(None, description="Full name")

class UserCreate(UserBase):
    """Schema for creating a user"""
    okta_id: str = Field(..., description="Okta user ID")

class UserUpdate(BaseModel):
    """Schema for updating a user"""
    email: Optional[EmailStr] = None
    username: Optional[str] = None
    full_name: Optional[str] = None
    is_active: Optional[bool] = None
    is_superuser: Optional[bool] = None

class UserResponse(UserBase, BaseResponse):
    """Schema for user response"""
    is_active: bool
    is_superuser: bool
    okta_id: str

class UserInDB(UserResponse):
    """Schema for user in database"""
    pass
