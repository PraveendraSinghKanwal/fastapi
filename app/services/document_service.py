import os
import uuid
import aiofiles
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from fastapi import UploadFile, HTTPException, status
import PyPDF2
import structlog

from app.core.config import settings
from app.models.document import Document, DocumentStatus, DocumentType
from app.schemas.document import DocumentCreate, DocumentUpdate
from app.models.user import User

logger = structlog.get_logger()

class DocumentService:
    """Service for document management and processing"""
    
    def __init__(self):
        self.upload_dir = settings.UPLOAD_DIR
        self.max_file_size = settings.MAX_FILE_SIZE
        self.allowed_extensions = settings.ALLOWED_EXTENSIONS
    
    async def upload_document(
        self,
        file: UploadFile,
        user: User,
        db: AsyncSession
    ) -> Document:
        """Upload and process a document"""
        
        # Validate file
        await self._validate_file(file)
        
        # Generate unique filename
        file_extension = os.path.splitext(file.filename)[1].lower()
        unique_filename = f"{uuid.uuid4()}{file_extension}"
        file_path = os.path.join(self.upload_dir, unique_filename)
        
        try:
            # Save file
            await self._save_file(file, file_path)
            
            # Create document record
            document_data = DocumentCreate(
                filename=unique_filename,
                original_filename=file.filename,
                file_path=file_path,
                file_size=os.path.getsize(file_path),
                file_type=self._get_document_type(file_extension),
                mime_type=file.content_type or "application/octet-stream",
                user_id=user.id
            )
            
            document = Document(**document_data.dict())
            db.add(document)
            await db.commit()
            await db.refresh(document)
            
            logger.info(
                "Document uploaded successfully",
                document_id=str(document.id),
                filename=file.filename,
                user_id=str(user.id)
            )
            
            return document
            
        except Exception as e:
            # Clean up file if database operation fails
            if os.path.exists(file_path):
                os.remove(file_path)
            logger.error("Document upload failed", error=str(e), filename=file.filename)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to upload document"
            )
    
    async def extract_text(self, document: Document) -> str:
        """Extract text from document based on type"""
        try:
            if document.file_type == DocumentType.PDF:
                return await self._extract_pdf_text(document.file_path)
            elif document.file_type == DocumentType.TXT:
                return await self._extract_txt_text(document.file_path)
            else:
                raise ValueError(f"Unsupported file type: {document.file_type}")
                
        except Exception as e:
            logger.error("Text extraction failed", error=str(e), document_id=str(document.id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to extract text from document"
            )
    
    async def update_document_status(
        self,
        document: Document,
        status: DocumentStatus,
        extracted_text: Optional[str] = None,
        error: Optional[str] = None,
        db: AsyncSession = None
    ) -> Document:
        """Update document processing status"""
        
        update_data = DocumentUpdate(status=status)
        
        if extracted_text:
            update_data.extracted_text = extracted_text
            update_data.text_length = len(extracted_text)
        
        if error:
            update_data.processing_error = error
        
        document.update(**update_data.dict(exclude_unset=True))
        
        if db:
            await db.commit()
            await db.refresh(document)
        
        logger.info(
            "Document status updated",
            document_id=str(document.id),
            status=status.value
        )
        
        return document
    
    async def get_user_documents(
        self,
        user: User,
        db: AsyncSession,
        skip: int = 0,
        limit: int = 100
    ) -> tuple[List[Document], int]:
        """Get paginated documents for a user"""
        
        # Get total count
        count_stmt = select(func.count(Document.id)).where(Document.user_id == user.id)
        total_result = await db.execute(count_stmt)
        total = total_result.scalar()
        
        # Get documents
        stmt = (
            select(Document)
            .where(Document.user_id == user.id)
            .order_by(Document.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        
        result = await db.execute(stmt)
        documents = result.scalars().all()
        
        return documents, total
    
    async def get_document(self, document_id: str, user: User, db: AsyncSession) -> Document:
        """Get a specific document by ID"""
        stmt = select(Document).where(
            Document.id == document_id,
            Document.user_id == user.id
        )
        
        result = await db.execute(stmt)
        document = result.scalar_one_or_none()
        
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        return document
    
    async def delete_document(self, document: Document, db: AsyncSession) -> bool:
        """Delete a document and its file"""
        try:
            # Remove file
            if os.path.exists(document.file_path):
                os.remove(document.file_path)
            
            # Remove from database
            await db.delete(document)
            await db.commit()
            
            logger.info("Document deleted", document_id=str(document.id))
            return True
            
        except Exception as e:
            logger.error("Document deletion failed", error=str(e), document_id=str(document.id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to delete document"
            )
    
    async def _validate_file(self, file: UploadFile) -> None:
        """Validate uploaded file"""
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No filename provided"
            )
        
        file_extension = os.path.splitext(file.filename)[1].lower()
        if file_extension not in self.allowed_extensions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File type not allowed. Allowed types: {', '.join(self.allowed_extensions)}"
            )
        
        # Check file size (if available)
        if hasattr(file, 'size') and file.size and file.size > self.max_file_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File too large. Maximum size: {self.max_file_size / (1024*1024):.1f}MB"
            )
    
    async def _save_file(self, file: UploadFile, file_path: str) -> None:
        """Save uploaded file to disk"""
        async with aiofiles.open(file_path, 'wb') as f:
            content = await file.read()
            await f.write(content)
    
    def _get_document_type(self, extension: str) -> DocumentType:
        """Map file extension to document type"""
        extension_map = {
            '.pdf': DocumentType.PDF,
            '.txt': DocumentType.TXT,
            '.docx': DocumentType.DOCX
        }
        return extension_map.get(extension, DocumentType.PDF)
    
    async def _extract_pdf_text(self, file_path: str) -> str:
        """Extract text from PDF file"""
        text = ""
        with open(file_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page in pdf_reader.pages:
                text += page.extract_text() + "\n"
        return text.strip()
    
    async def _extract_txt_text(self, file_path: str) -> str:
        """Extract text from TXT file"""
        async with aiofiles.open(file_path, 'r', encoding='utf-8') as file:
            return await file.read()
