from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from uuid import UUID
from datetime import datetime
from app.schemas.base import BaseResponse
from app.models.processing_job import JobStatus, JobType

class ProcessingJobBase(BaseModel):
    """Base processing job schema"""
    job_type: JobType = Field(..., description="Type of processing job")
    prompt_template: Optional[str] = Field(None, description="Prompt template used")
    parameters: Optional[Dict[str, Any]] = Field(None, description="Job parameters")

class ProcessingJobCreate(ProcessingJobBase):
    """Schema for creating a processing job"""
    document_id: UUID = Field(..., description="Document ID")
    user_id: UUID = Field(..., description="User ID")

class ProcessingJobUpdate(BaseModel):
    """Schema for updating a processing job"""
    status: Optional[JobStatus] = None
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    processing_time: Optional[str] = None
    tokens_used: Optional[int] = None

class ProcessingJobResponse(ProcessingJobBase, BaseResponse):
    """Schema for processing job response"""
    status: JobStatus
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    processing_time: Optional[str] = None
    tokens_used: Optional[int] = None
    celery_task_id: Optional[str] = None
    document_id: UUID
    user_id: UUID
