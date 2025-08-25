from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from uuid import UUID
from datetime import datetime
from app.schemas.base import BaseResponse

class AIResponseBase(BaseModel):
    """Base AI response schema"""
    response_text: str = Field(..., description="AI response text")
    structured_data: Optional[Dict[str, Any]] = Field(None, description="Structured response data")
    model_used: str = Field(..., description="AI model used")
    prompt_used: str = Field(..., description="Prompt used for generation")
    response_type: str = Field(..., description="Type of response (analysis, summary, qa)")

class AIResponseCreate(AIResponseBase):
    """Schema for creating an AI response"""
    response_time: Optional[str] = Field(None, description="Response time in seconds")
    tokens_input: Optional[int] = Field(None, description="Input tokens used")
    tokens_output: Optional[int] = Field(None, description="Output tokens used")
    total_cost: Optional[str] = Field(None, description="Total cost in USD")
    confidence_score: Optional[str] = Field(None, description="Confidence score (0.0-1.0)")
    relevance_score: Optional[str] = Field(None, description="Relevance score (0.0-1.0)")

class AIResponseUpdate(BaseModel):
    """Schema for updating an AI response"""
    response_text: Optional[str] = None
    structured_data: Optional[Dict[str, Any]] = None
    confidence_score: Optional[str] = None
    relevance_score: Optional[str] = None

class AIResponseResponse(AIResponseBase, BaseResponse):
    """Schema for AI response response"""
    response_time: Optional[str] = None
    tokens_input: Optional[int] = None
    tokens_output: Optional[int] = None
    total_cost: Optional[str] = None
    confidence_score: Optional[str] = None
    relevance_score: Optional[str] = None
    processing_job_id: UUID
    document_id: UUID
    user_id: UUID
