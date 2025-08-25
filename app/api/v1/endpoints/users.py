from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import get_current_active_user, get_current_superuser
from app.db.session import get_async_db
from app.models.user import User
from app.schemas.user import UserResponse, UserUpdate

logger = structlog.get_logger()
router = APIRouter()

@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_active_user)
):
    """Get current user information"""
    return current_user

@router.put("/me", response_model=UserResponse)
async def update_current_user(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Update current user information"""
    
    # Update user fields
    for field, value in user_update.dict(exclude_unset=True).items():
        if hasattr(current_user, field):
            setattr(current_user, field, value)
    
    await db.commit()
    await db.refresh(current_user)
    
    logger.info("User updated", user_id=str(current_user.id))
    return current_user

@router.get("/me/documents")
async def get_current_user_documents(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Get current user's documents summary"""
    
    from app.services.document_service import DocumentService
    
    document_service = DocumentService()
    documents, total = await document_service.get_user_documents(
        current_user, db, skip=0, limit=1000
    )
    
    # Calculate statistics
    total_size = sum(doc.file_size for doc in documents)
    processed_count = sum(1 for doc in documents if doc.status.value == "processed")
    failed_count = sum(1 for doc in documents if doc.status.value == "failed")
    
    return {
        "user_id": str(current_user.id),
        "total_documents": total,
        "total_size_bytes": total_size,
        "total_size_mb": round(total_size / (1024 * 1024), 2),
        "processed_documents": processed_count,
        "failed_documents": failed_count,
        "pending_documents": total - processed_count - failed_count
    }

@router.get("/me/processing-jobs")
async def get_current_user_processing_jobs(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_db)
):
    """Get current user's processing jobs summary"""
    
    from sqlalchemy import select, func
    from app.models.processing_job import ProcessingJob, JobStatus
    
    # Get job statistics
    stmt = select(
        ProcessingJob.job_type,
        ProcessingJob.status,
        func.count(ProcessingJob.id).label("count")
    ).where(
        ProcessingJob.user_id == current_user.id
    ).group_by(
        ProcessingJob.job_type,
        ProcessingJob.status
    )
    
    result = await db.execute(stmt)
    job_stats = result.all()
    
    # Organize statistics
    stats = {}
    for job_type, status, count in job_stats:
        if job_type.value not in stats:
            stats[job_type.value] = {}
        stats[job_type.value][status.value] = count
    
    return {
        "user_id": str(current_user.id),
        "job_statistics": stats
    }

# Admin endpoints (superuser only)
@router.get("/", response_model=list[UserResponse])
async def get_all_users(
    current_user: User = Depends(get_current_superuser),
    db: AsyncSession = Depends(get_async_db)
):
    """Get all users (admin only)"""
    
    from sqlalchemy import select
    
    stmt = select(User).order_by(User.created_at.desc())
    result = await db.execute(stmt)
    users = result.scalars().all()
    
    return users

@router.get("/{user_id}", response_model=UserResponse)
async def get_user_by_id(
    user_id: str,
    current_user: User = Depends(get_current_superuser),
    db: AsyncSession = Depends(get_async_db)
):
    """Get user by ID (admin only)"""
    
    from sqlalchemy import select
    
    stmt = select(User).where(User.id == user_id)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    return user

@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: str,
    user_update: UserUpdate,
    current_user: User = Depends(get_current_superuser),
    db: AsyncSession = Depends(get_async_db)
):
    """Update user (admin only)"""
    
    from sqlalchemy import select
    
    stmt = select(User).where(User.id == user_id)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Update user fields
    for field, value in user_update.dict(exclude_unset=True).items():
        if hasattr(user, field):
            setattr(user, field, value)
    
    await db.commit()
    await db.refresh(user)
    
    logger.info("User updated by admin", user_id=str(user.id), admin_id=str(current_user.id))
    return user
