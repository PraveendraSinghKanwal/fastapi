from pydantic import BaseModel
from typing import Optional

class Token(BaseModel):
    """Token schema"""
    access_token: str
    token_type: str

class TokenData(BaseModel):
    """Token data schema"""
    username: Optional[str] = None
    email: Optional[str] = None
    full_name: Optional[str] = None
    okta_id: Optional[str] = None
