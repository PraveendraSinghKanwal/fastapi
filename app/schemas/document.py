from pydantic import BaseModel, Field
from typing import Optional, List
from uuid import UUID
from datetime import datetime
from app.schemas.base import BaseResponse
from app.models.document import DocumentStatus, DocumentType

class DocumentBase(BaseModel):
    """Base document schema"""
    filename: str = Field(..., description="Stored filename")
    original_filename: str = Field(..., description="Original filename")
    file_type: DocumentType = Field(..., description="Document type")
    mime_type: str = Field(..., description="MIME type")

class DocumentCreate(DocumentBase):
    """Schema for creating a document"""
    file_path: str = Field(..., description="File storage path")
    file_size: int = Field(..., description="File size in bytes")
    user_id: UUID = Field(..., description="User ID")

class DocumentUpdate(BaseModel):
    """Schema for updating a document"""
    extracted_text: Optional[str] = Field(None, description="Extracted text content")
    text_length: Optional[int] = Field(None, description="Length of extracted text")
    status: Optional[DocumentStatus] = Field(None, description="Processing status")
    processing_error: Optional[str] = Field(None, description="Processing error message")

class DocumentResponse(DocumentBase, BaseResponse):
    """Schema for document response"""
    file_path: str
    file_size: int
    extracted_text: Optional[str] = None
    text_length: Optional[int] = None
    status: DocumentStatus
    processing_error: Optional[str] = None
    user_id: UUID

class DocumentInDB(DocumentResponse):
    """Schema for document in database"""
    pass

class DocumentListResponse(BaseModel):
    """Schema for paginated document list"""
    documents: List[DocumentResponse]
    total: int
    page: int
    size: int
    pages: int
