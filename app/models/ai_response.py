from sqlalchemy import Column, String, Text, ForeignKey, JSON, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import uuid
from .base import Base

class AIResponse(Base):
    __tablename__ = "ai_responses"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Response content
    response_text = Column(Text, nullable=False)
    structured_data = Column(JSON, nullable=True)  # Structured output from LLM
    
    # Metadata
    model_used = Column(String(100), nullable=False)
    prompt_used = Column(Text, nullable=False)
    response_type = Column(String(50), nullable=False)  # e.g., "summary", "analysis", "qa"
    
    # Performance metrics
    response_time = Column(String(50), nullable=True)  # Time taken by LLM
    tokens_input = Column(Integer, nullable=True)
    tokens_output = Column(Integer, nullable=True)
    total_cost = Column(String(20), nullable=True)  # Cost in USD
    
    # Quality metrics
    confidence_score = Column(String(10), nullable=True)  # 0.0-1.0
    relevance_score = Column(String(10), nullable=True)  # 0.0-1.0
    
    # Relationships
    processing_job_id = Column(UUID(as_uuid=True), ForeignKey("processing_jobs.id"), nullable=False)
    processing_job = relationship("ProcessingJob")
    
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    
    def __repr__(self):
        return f"<AIResponse(id={self.id}, type='{self.response_type}', model='{self.model_used}')>"
