from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import structlog

from app.core.auth import get_current_active_user
from app.db.session import get_async_db
from app.models.user import User
from app.models.document import Document
from app.schemas.document import DocumentResponse, DocumentListResponse
from app.services.document_service import DocumentService
from app.services.processing_service import ProcessingService

logger = structlog.get_logger()
router = APIRouter()

@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Upload a new document for processing"""
    
    document_service = DocumentService()
    
    try:
        document = await document_service.upload_document(file, current_user, db)
        
        # Start processing workflow
        processing_service = ProcessingService()
        await processing_service.process_document_async(document, current_user, db)
        
        return document
        
    except Exception as e:
        logger.error("Document upload failed", error=str(e), user_id=str(current_user.id))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to upload document"
        )

@router.get("/", response_model=DocumentListResponse)
async def get_documents(
    skip: int = Query(0, ge=0, description="Number of documents to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of documents to return"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Get paginated list of user's documents"""
    
    document_service = DocumentService()
    documents, total = await document_service.get_user_documents(
        current_user, db, skip=skip, limit=limit
    )
    
    # Calculate pagination info
    pages = (total + limit - 1) // limit if total > 0 else 0
    
    return DocumentListResponse(
        documents=documents,
        total=total,
        page=skip // limit + 1,
        size=limit,
        pages=pages
    )

@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Get a specific document by ID"""
    
    document_service = DocumentService()
    document = await document_service.get_document(document_id, current_user, db)
    
    return document

@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Delete a document"""
    
    document_service = DocumentService()
    document = await document_service.get_document(document_id, current_user, db)
    
    await document_service.delete_document(document, db)
    
    return None

@router.post("/{document_id}/extract-text", response_model=DocumentResponse)
async def extract_text(
    document_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Manually trigger text extraction for a document"""
    
    document_service = DocumentService()
    document = await document_service.get_document(document_id, current_user, db)
    
    if document.status.value == "processed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document already processed"
        )
    
    try:
        extracted_text = await document_service.extract_text(document)
        document = await document_service.update_document_status(
            document=document,
            status="processed",
            extracted_text=extracted_text,
            db=db
        )
        
        return document
        
    except Exception as e:
        logger.error("Text extraction failed", error=str(e), document_id=document_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to extract text"
        )

@router.get("/{document_id}/content")
async def get_document_content(
    document_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Get extracted text content of a document"""
    
    document_service = DocumentService()
    document = await document_service.get_document(document_id, current_user, db)
    
    if not document.extracted_text:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document text not extracted yet"
        )
    
    return {
        "document_id": str(document.id),
        "filename": document.original_filename,
        "content": document.extracted_text,
        "content_length": document.text_length
    }
