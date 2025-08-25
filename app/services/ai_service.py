import json
import time
from typing import Dict, Any, Optional, List
from openai import AsyncOpenAI
import structlog
from fastapi import HTTPException, status

from app.core.config import settings
from app.models.document import Document
from app.schemas.ai_response import AIResponseCreate

logger = structlog.get_logger()

class AIService:
    """Service for AI/LLM operations"""
    
    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = settings.OPENAI_MODEL
        self.default_prompts = self._load_default_prompts()
    
    async def process_document(
        self,
        document: Document,
        prompt_type: str = "analysis",
        custom_prompt: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None
    ) -> AIResponseCreate:
        """Process document with AI based on prompt type"""
        
        if not document.extracted_text:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Document text not extracted yet"
            )
        
        # Get prompt template
        if custom_prompt:
            prompt = custom_prompt
        else:
            prompt = self._get_prompt_template(prompt_type, document)
        
        # Prepare system message
        system_message = self._create_system_message(prompt_type, parameters)
        
        try:
            start_time = time.time()
            
            # Call OpenAI API
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_message},
                    {"role": "user", "content": f"Document content:\n\n{document.extracted_text}"}
                ],
                temperature=parameters.get("temperature", 0.3) if parameters else 0.3,
                max_tokens=parameters.get("max_tokens", 2000) if parameters else 2000,
                response_format={"type": "json_object"} if prompt_type in ["analysis", "qa"] else None
            )
            
            processing_time = time.time() - start_time
            
            # Extract response
            ai_response = response.choices[0].message.content
            usage = response.usage
            
            # Parse structured response if applicable
            structured_data = None
            if prompt_type in ["analysis", "qa"]:
                try:
                    structured_data = json.loads(ai_response)
                except json.JSONDecodeError:
                    logger.warning("Failed to parse structured response", response=ai_response)
                    structured_data = {"raw_response": ai_response}
            
            # Calculate cost (approximate)
            cost = self._calculate_cost(usage.total_tokens)
            
            # Create response object
            response_data = AIResponseCreate(
                response_text=ai_response,
                structured_data=structured_data,
                model_used=self.model,
                prompt_used=prompt,
                response_type=prompt_type,
                response_time=f"{processing_time:.2f}",
                tokens_input=usage.prompt_tokens,
                tokens_output=usage.completion_tokens,
                total_cost=cost,
                confidence_score="0.8",  # Placeholder - could be enhanced with model confidence
                relevance_score="0.9"    # Placeholder - could be enhanced with relevance scoring
            )
            
            logger.info(
                "AI processing completed",
                document_id=str(document.id),
                prompt_type=prompt_type,
                processing_time=f"{processing_time:.2f}s",
                tokens_used=usage.total_tokens
            )
            
            return response_data
            
        except Exception as e:
            logger.error("AI processing failed", error=str(e), document_id=str(document.id))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"AI processing failed: {str(e)}"
            )
    
    async def analyze_document(self, document: Document, analysis_type: str = "general") -> AIResponseCreate:
        """Analyze document content with AI"""
        return await self.process_document(
            document=document,
            prompt_type="analysis",
            parameters={"analysis_type": analysis_type}
        )
    
    async def summarize_document(self, document: Document, summary_length: str = "medium") -> AIResponseCreate:
        """Generate document summary with AI"""
        return await self.process_document(
            document=document,
            prompt_type="summary",
            parameters={"summary_length": summary_length}
        )
    
    async def answer_question(
        self,
        document: Document,
        question: str,
        context_window: int = 4000
    ) -> AIResponseCreate:
        """Answer questions about document content"""
        
        # Truncate text if too long for context window
        text = document.extracted_text
        if len(text) > context_window:
            text = text[:context_window] + "..."
        
        # Create custom prompt for Q&A
        custom_prompt = f"Question: {question}\n\nPlease answer the question based on the document content provided."
        
        return await self.process_document(
            document=document,
            prompt_type="qa",
            custom_prompt=custom_prompt,
            parameters={"context_window": context_window}
        )
    
    def _load_default_prompts(self) -> Dict[str, str]:
        """Load default prompt templates"""
        return {
            "analysis": """You are an expert document analyst. Analyze the provided document and provide a comprehensive analysis including:
1. Key themes and topics
2. Main arguments or findings
3. Important data or statistics mentioned
4. Overall tone and style
5. Recommendations or conclusions

Provide your analysis in a structured JSON format with these fields:
{
    "themes": ["theme1", "theme2"],
    "main_arguments": ["argument1", "argument2"],
    "key_data": ["data1", "data2"],
    "tone": "description",
    "recommendations": ["rec1", "rec2"],
    "summary": "brief summary"
}""",
            
            "summary": """You are an expert summarizer. Create a clear, concise summary of the provided document. Focus on:
1. Main points and key findings
2. Important conclusions
3. Essential details that support the main points

Provide a well-structured summary that captures the essence of the document.""",
            
            "qa": """You are an expert assistant. Answer the user's question based on the provided document content. 

Guidelines:
- Only answer based on information present in the document
- If the document doesn't contain enough information to answer the question, say so
- Provide specific references to the document when possible
- Be concise but thorough

Provide your answer in a structured JSON format:
{
    "answer": "your answer here",
    "confidence": "high/medium/low",
    "supporting_evidence": ["evidence1", "evidence2"],
    "source_sections": ["relevant text from document"]
}"""
        }
    
    def _get_prompt_template(self, prompt_type: str, document: Document) -> str:
        """Get appropriate prompt template"""
        if prompt_type not in self.default_prompts:
            raise ValueError(f"Unknown prompt type: {prompt_type}")
        
        base_prompt = self.default_prompts[prompt_type]
        
        # Customize prompt based on document type if needed
        if document.file_type.value == "pdf":
            base_prompt += "\n\nNote: This document is a PDF. Pay attention to any formatting or structural elements that might be important."
        
        return base_prompt
    
    def _create_system_message(self, prompt_type: str, parameters: Optional[Dict[str, Any]]) -> str:
        """Create system message for OpenAI API"""
        system_message = self.default_prompts.get(prompt_type, "")
        
        if parameters:
            # Add parameter-specific instructions
            if "analysis_type" in parameters:
                system_message += f"\n\nFocus your analysis on: {parameters['analysis_type']}"
            
            if "summary_length" in parameters:
                length_guide = {
                    "short": "Keep the summary very brief (2-3 sentences)",
                    "medium": "Provide a balanced summary (4-6 sentences)",
                    "long": "Provide a comprehensive summary (8-10 sentences)"
                }
                system_message += f"\n\n{length_guide.get(parameters['summary_length'], '')}"
        
        return system_message
    
    def _calculate_cost(self, total_tokens: int) -> str:
        """Calculate approximate cost for OpenAI API call"""
        # Rough cost estimation (GPT-4 pricing)
        cost_per_1k_tokens = 0.03  # $0.03 per 1K tokens
        cost = (total_tokens / 1000) * cost_per_1k_tokens
        return f"${cost:.4f}"
    
    async def health_check(self) -> Dict[str, Any]:
        """Check AI service health"""
        try:
            # Simple API call to verify connectivity
            response = await self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": "Hello"}],
                max_tokens=5
            )
            
            return {
                "status": "healthy",
                "model": self.model,
                "response_time": "ok"
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "model": self.model
            }
