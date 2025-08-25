from sqlalchemy import Column, String, Text, ForeignKey, Enum, JSON, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import uuid
import enum
from .base import Base

class JobStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class JobType(str, enum.Enum):
    TEXT_EXTRACTION = "text_extraction"
    AI_ANALYSIS = "ai_analysis"
    SUMMARIZATION = "summarization"
    QUESTION_ANSWERING = "question_answering"

class ProcessingJob(Base):
    __tablename__ = "processing_jobs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_type = Column(Enum(JobType), nullable=False)
    status = Column(Enum(JobStatus), default=JobStatus.PENDING, nullable=False)
    
    # Job configuration
    prompt_template = Column(Text, nullable=True)
    parameters = Column(JSON, nullable=True)  # Additional parameters for the job
    
    # Processing results
    result = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    
    # Performance metrics
    processing_time = Column(String(50), nullable=True)  # Duration in seconds
    tokens_used = Column(Integer, nullable=True)
    
    # External references
    celery_task_id = Column(String(255), nullable=True)
    
    # Relationships
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id"), nullable=False)
    document = relationship("Document", back_populates="processing_jobs")
    
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    
    def __repr__(self):
        return f"<ProcessingJob(id={self.id}, type='{self.job_type}', status='{self.status}')>"
