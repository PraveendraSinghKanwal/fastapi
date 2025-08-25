from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
import structlog
from datetime import datetime

from app.db.session import get_async_db
from app.services.ai_service import AIService

logger = structlog.get_logger()
router = APIRouter()

@router.get("/")
async def health_check():
    """Basic health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "AI Backend Application"
    }

@router.get("/detailed")
async def detailed_health_check(
    db: AsyncSession = Depends(get_async_db)
):
    """Detailed health check with database and external service status"""
    
    health_status = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "AI Backend Application",
        "checks": {}
    }
    
    # Database health check
    try:
        from sqlalchemy import text
        result = await db.execute(text("SELECT 1"))
        result.scalar()
        health_status["checks"]["database"] = {
            "status": "healthy",
            "response_time": "ok"
        }
    except Exception as e:
        health_status["checks"]["database"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        health_status["status"] = "unhealthy"
    
    # AI service health check
    try:
        ai_service = AIService()
        ai_health = await ai_service.health_check()
        health_status["checks"]["ai_service"] = ai_health
        
        if ai_health["status"] == "unhealthy":
            health_status["status"] = "degraded"
            
    except Exception as e:
        health_status["checks"]["ai_service"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        health_status["status"] = "degraded"
    
    # Overall status determination
    if health_status["status"] == "healthy":
        health_status["overall_status"] = "healthy"
    elif health_status["status"] == "degraded":
        health_status["overall_status"] = "degraded"
    else:
        health_status["overall_status"] = "unhealthy"
    
    return health_status

@router.get("/ready")
async def readiness_check(
    db: AsyncSession = Depends(get_async_db)
):
    """Readiness check for Kubernetes/load balancer health checks"""
    
    try:
        # Check database connectivity
        from sqlalchemy import text
        result = await db.execute(text("SELECT 1"))
        result.scalar()
        
        # Check AI service
        ai_service = AIService()
        ai_health = await ai_service.health_check()
        
        if ai_health["status"] == "healthy":
            return {"status": "ready"}
        else:
            return {"status": "not_ready", "reason": "AI service unavailable"}
            
    except Exception as e:
        return {"status": "not_ready", "reason": str(e)}

@router.get("/live")
async def liveness_check():
    """Liveness check for Kubernetes health checks"""
    return {"status": "alive"}
