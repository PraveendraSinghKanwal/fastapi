import asyncio
from typing import Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import structlog

from app.models.document import Document, DocumentStatus
from app.models.processing_job import ProcessingJob, JobStatus, JobType
from app.models.ai_response import AIResponse
from app.services.document_service import DocumentService
from app.services.ai_service import AIService
from app.models.user import User

logger = structlog.get_logger()

class ProcessingService:
    """Service for orchestrating document processing workflows"""
    
    def __init__(self):
        self.document_service = DocumentService()
        self.ai_service = AIService()
    
    async def process_document_workflow(
        self,
        document: Document,
        user: User,
        db: AsyncSession,
        ai_analysis: bool = True,
        analysis_type: str = "general"
    ) -> Dict[str, Any]:
        """Complete document processing workflow"""
        
        try:
            # Step 1: Extract text from document
            logger.info("Starting text extraction", document_id=str(document.id))
            await self._update_job_status(document, JobType.TEXT_EXTRACTION, JobStatus.RUNNING, db)
            
            extracted_text = await self.document_service.extract_text(document)
            
            # Update document with extracted text
            await self.document_service.update_document_status(
                document=document,
                status=DocumentStatus.PROCESSED,
                extracted_text=extracted_text,
                db=db
            )
            
            await self._update_job_status(document, JobType.TEXT_EXTRACTION, JobStatus.COMPLETED, db)
            logger.info("Text extraction completed", document_id=str(document.id))
            
            # Step 2: AI Analysis (if requested)
            ai_response = None
            if ai_analysis and extracted_text:
                logger.info("Starting AI analysis", document_id=str(document.id))
                await self._update_job_status(document, JobType.AI_ANALYSIS, JobStatus.RUNNING, db)
                
                ai_response = await self.ai_service.analyze_document(
                    document=document,
                    analysis_type=analysis_type
                )
                
                # Save AI response to database
                ai_response_obj = AIResponse(
                    **ai_response.dict(),
                    processing_job_id=document.processing_jobs[-1].id,
                    document_id=document.id,
                    user_id=user.id
                )
                
                db.add(ai_response_obj)
                await db.commit()
                await db.refresh(ai_response_obj)
                
                await self._update_job_status(document, JobType.AI_ANALYSIS, JobStatus.COMPLETED, db)
                logger.info("AI analysis completed", document_id=str(document.id))
            
            return {
                "document_id": str(document.id),
                "status": "completed",
                "extracted_text_length": len(extracted_text),
                "ai_analysis": ai_response is not None,
                "ai_response": ai_response.dict() if ai_response else None
            }
            
        except Exception as e:
            logger.error("Document processing workflow failed", error=str(e), document_id=str(document.id))
            
            # Update document status to failed
            await self.document_service.update_document_status(
                document=document,
                status=DocumentStatus.FAILED,
                error=str(e),
                db=db
            )
            
            # Update job status to failed
            current_job = await self._get_current_job(document, db)
            if current_job:
                await self._update_job_status(document, current_job.job_type, JobStatus.FAILED, db, error=str(e))
            
            raise
    
    async def process_document_async(
        self,
        document: Document,
        user: User,
        db: AsyncSession,
        ai_analysis: bool = True,
        analysis_type: str = "general"
    ) -> str:
        """Start asynchronous document processing (for Celery integration)"""
        
        # Create processing job
        job = ProcessingJob(
            job_type=JobType.TEXT_EXTRACTION,
            status=JobStatus.PENDING,
            document_id=document.id,
            user_id=user.id,
            prompt_template="Document text extraction and AI analysis",
            parameters={
                "ai_analysis": ai_analysis,
                "analysis_type": analysis_type
            }
        )
        
        db.add(job)
        await db.commit()
        await db.refresh(job)
        
        # In a real implementation, this would trigger a Celery task
        # For now, we'll process it in the background
        asyncio.create_task(
            self._process_background(document, user, db, job, ai_analysis, analysis_type)
        )
        
        return str(job.id)
    
    async def _process_background(
        self,
        document: Document,
        user: User,
        db: AsyncSession,
        job: ProcessingJob,
        ai_analysis: bool,
        analysis_type: str
    ):
        """Background processing task"""
        try:
            await self.process_document_workflow(document, user, db, ai_analysis, analysis_type)
        except Exception as e:
            logger.error("Background processing failed", error=str(e), document_id=str(document.id))
    
    async def get_processing_status(
        self,
        document: Document,
        db: AsyncSession
    ) -> Dict[str, Any]:
        """Get current processing status for a document"""
        
        jobs = await self._get_document_jobs(document, db)
        
        status_info = {
            "document_id": str(document.id),
            "document_status": document.status.value,
            "jobs": []
        }
        
        for job in jobs:
            job_info = {
                "job_id": str(job.id),
                "job_type": job.job_type.value,
                "status": job.status.value,
                "created_at": job.created_at.isoformat(),
                "updated_at": job.updated_at.isoformat()
            }
            
            if job.status == JobStatus.COMPLETED:
                job_info["result"] = job.result
                job_info["processing_time"] = job.processing_time
                job_info["tokens_used"] = job.tokens_used
            
            if job.status == JobStatus.FAILED:
                job_info["error"] = job.processing_error
            
            status_info["jobs"].append(job_info)
        
        return status_info
    
    async def _update_job_status(
        self,
        document: Document,
        job_type: JobType,
        status: JobStatus,
        db: AsyncSession,
        error: Optional[str] = None,
        result: Optional[Dict[str, Any]] = None
    ) -> ProcessingJob:
        """Update or create processing job status"""
        
        # Find existing job or create new one
        job = await self._get_job_by_type(document, job_type, db)
        
        if not job:
            job = ProcessingJob(
                job_type=job_type,
                status=status,
                document_id=document.id,
                user_id=document.user_id
            )
            db.add(job)
        else:
            job.status = status
        
        if error:
            job.error_message = error
        
        if result:
            job.result = result
        
        await db.commit()
        await db.refresh(job)
        
        return job
    
    async def _get_job_by_type(
        self,
        document: Document,
        job_type: JobType,
        db: AsyncSession
    ) -> Optional[ProcessingJob]:
        """Get processing job by type for a document"""
        stmt = select(ProcessingJob).where(
            ProcessingJob.document_id == document.id,
            ProcessingJob.job_type == job_type
        )
        
        result = await db.execute(stmt)
        return result.scalar_one_or_none()
    
    async def _get_current_job(
        self,
        document: Document,
        db: AsyncSession
    ) -> Optional[ProcessingJob]:
        """Get the most recent processing job for a document"""
        stmt = (
            select(ProcessingJob)
            .where(ProcessingJob.document_id == document.id)
            .order_by(ProcessingJob.created_at.desc())
            .limit(1)
        )
        
        result = await db.execute(stmt)
        return result.scalar_one_or_none()
    
    async def _get_document_jobs(
        self,
        document: Document,
        db: AsyncSession
    ) -> list[ProcessingJob]:
        """Get all processing jobs for a document"""
        stmt = (
            select(ProcessingJob)
            .where(ProcessingJob.document_id == document.id)
            .order_by(ProcessingJob.created_at.asc())
        )
        
        result = await db.execute(stmt)
        return result.scalars().all()
    
    async def cancel_processing(
        self,
        document: Document,
        db: AsyncSession
    ) -> bool:
        """Cancel ongoing processing for a document"""
        
        # Get current running jobs
        stmt = select(ProcessingJob).where(
            ProcessingJob.document_id == document.id,
            ProcessingJob.status.in_([JobStatus.PENDING, JobStatus.RUNNING])
        )
        
        result = await db.execute(stmt)
        running_jobs = result.scalars().all()
        
        for job in running_jobs:
            job.status = JobStatus.CANCELLED
            job.error_message = "Processing cancelled by user"
        
        await db.commit()
        
        logger.info("Processing cancelled", document_id=str(document.id), jobs_cancelled=len(running_jobs))
        return True
