from fastapi import APIRouter, Depends, HTTPException, status, Body
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Dict, Any, Optional
import structlog

from app.core.auth import get_current_active_user
from app.db.session import get_async_db
from app.models.user import User
from app.models.document import Document
from app.schemas.ai_response import AIResponseResponse
from app.services.document_service import DocumentService
from app.services.processing_service import ProcessingService
from app.services.ai_service import AIService

logger = structlog.get_logger()
router = APIRouter()

@router.post("/{document_id}/analyze", response_model=AIResponseResponse)
async def analyze_document(
    document_id: str,
    analysis_type: str = Body("general", embed=True),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Analyze document content with AI"""
    
    document_service = DocumentService()
    document = await document_service.get_document(document_id, current_user, db)
    
    if not document.extracted_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document text not extracted yet. Please extract text first."
        )
    
    ai_service = AIService()
    
    try:
        ai_response = await ai_service.analyze_document(
            document=document,
            analysis_type=analysis_type
        )
        
        # Save response to database
        from app.models.ai_response import AIResponse
        from app.models.processing_job import ProcessingJob, JobType, JobStatus
        
        # Create or update processing job
        job = ProcessingJob(
            job_type=JobType.AI_ANALYSIS,
            status=JobStatus.COMPLETED,
            document_id=document.id,
            user_id=current_user.id,
            prompt_template="Document analysis",
            parameters={"analysis_type": analysis_type},
            result={"analysis_type": analysis_type},
            processing_time=ai_response.response_time,
            tokens_used=ai_response.tokens_input + ai_response.tokens_output
        )
        
        db.add(job)
        await db.commit()
        await db.refresh(job)
        
        # Create AI response record
        ai_response_obj = AIResponse(
            **ai_response.dict(),
            processing_job_id=job.id,
            document_id=document.id,
            user_id=current_user.id
        )
        
        db.add(ai_response_obj)
        await db.commit()
        await db.refresh(ai_response_obj)
        
        return ai_response_obj
        
    except Exception as e:
        logger.error("AI analysis failed", error=str(e), document_id=document_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AI analysis failed: {str(e)}"
        )

@router.post("/{document_id}/summarize", response_model=AIResponseResponse)
async def summarize_document(
    document_id: str,
    summary_length: str = Body("medium", embed=True),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Generate document summary with AI"""
    
    document_service = DocumentService()
    document = await document_service.get_document(document_id, current_user, db)
    
    if not document.extracted_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document text not extracted yet. Please extract text first."
        )
    
    ai_service = AIService()
    
    try:
        ai_response = await ai_service.summarize_document(
            document=document,
            summary_length=summary_length
        )
        
        # Save response to database (similar to analyze endpoint)
        from app.models.ai_response import AIResponse
        from app.models.processing_job import ProcessingJob, JobType, JobStatus
        
        job = ProcessingJob(
            job_type=JobType.SUMMARIZATION,
            status=JobStatus.COMPLETED,
            document_id=document.id,
            user_id=current_user.id,
            prompt_template="Document summarization",
            parameters={"summary_length": summary_length},
            result={"summary_length": summary_length},
            processing_time=ai_response.response_time,
            tokens_used=ai_response.tokens_input + ai_response.tokens_output
        )
        
        db.add(job)
        await db.commit()
        await db.refresh(job)
        
        ai_response_obj = AIResponse(
            **ai_response.dict(),
            processing_job_id=job.id,
            document_id=document.id,
            user_id=current_user.id
        )
        
        db.add(ai_response_obj)
        await db.commit()
        await db.refresh(ai_response_obj)
        
        return ai_response_obj
        
    except Exception as e:
        logger.error("Document summarization failed", error=str(e), document_id=document_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Document summarization failed: {str(e)}"
        )

@router.post("/{document_id}/ask")
async def ask_question(
    document_id: str,
    question: str = Body(..., embed=True),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Ask a question about document content"""
    
    document_service = DocumentService()
    document = await document_service.get_document(document_id, current_user, db)
    
    if not document.extracted_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document text not extracted yet. Please extract text first."
        )
    
    ai_service = AIService()
    
    try:
        ai_response = await ai_service.answer_question(
            document=document,
            question=question
        )
        
        # Save response to database
        from app.models.ai_response import AIResponse
        from app.models.processing_job import ProcessingJob, JobType, JobStatus
        
        job = ProcessingJob(
            job_type=JobType.QUESTION_ANSWERING,
            status=JobStatus.COMPLETED,
            document_id=document.id,
            user_id=current_user.id,
            prompt_template="Question answering",
            parameters={"question": question},
            result={"question": question},
            processing_time=ai_response.response_time,
            tokens_used=ai_response.tokens_input + ai_response.tokens_output
        )
        
        db.add(job)
        await db.commit()
        await db.refresh(job)
        
        ai_response_obj = AIResponse(
            **ai_response.dict(),
            processing_job_id=job.id,
            document_id=document.id,
            user_id=current_user.id
        )
        
        db.add(ai_response_obj)
        await db.commit()
        await db.refresh(ai_response_obj)
        
        return ai_response_obj
        
    except Exception as e:
        logger.error("Question answering failed", error=str(e), document_id=document_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Question answering failed: {str(e)}"
        )

@router.get("/{document_id}/status")
async def get_processing_status(
    document_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Get processing status for a document"""
    
    document_service = DocumentService()
    document = await document_service.get_document(document_id, current_user, db)
    
    processing_service = ProcessingService()
    status_info = await processing_service.get_processing_status(document, db)
    
    return status_info

@router.post("/{document_id}/cancel")
async def cancel_processing(
    document_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Cancel ongoing processing for a document"""
    
    document_service = DocumentService()
    document = await document_service.get_document(document_id, current_user, db)
    
    processing_service = ProcessingService()
    success = await processing_service.cancel_processing(document, db)
    
    return {"message": "Processing cancelled successfully", "success": success}

@router.post("/{document_id}/reprocess")
async def reprocess_document(
    document_id: str,
    ai_analysis: bool = Body(True, embed=True),
    analysis_type: str = Body("general", embed=True),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Reprocess a document (extract text and optionally run AI analysis)"""
    
    document_service = DocumentService()
    document = await document_service.get_document(document_id, current_user, db)
    
    processing_service = ProcessingService()
    
    try:
        result = await processing_service.process_document_workflow(
            document=document,
            user=current_user,
            db=db,
            ai_analysis=ai_analysis,
            analysis_type=analysis_type
        )
        
        return {
            "message": "Document reprocessed successfully",
            "result": result
        }
        
    except Exception as e:
        logger.error("Document reprocessing failed", error=str(e), document_id=document_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Document reprocessing failed: {str(e)}"
        )
