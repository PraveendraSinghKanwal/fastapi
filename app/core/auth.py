from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
import httpx
import structlog

from app.core.config import settings
from app.db.session import get_async_db
from app.models.user import User
from app.schemas.auth import TokenData

logger = structlog.get_logger()

# Security
security = HTTPBearer()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class AuthService:
    """Authentication service for Okta integration"""
    
    def __init__(self):
        self.okta_domain = settings.OKTA_DOMAIN
        self.okta_client_id = settings.OKTA_CLIENT_ID
        self.okta_audience = settings.OKTA_AUDIENCE
    
    async def verify_token(self, token: str) -> TokenData:
        """Verify JWT token from Okta"""
        try:
            # Get Okta public keys
            jwks_url = f"https://{self.okta_domain}/oauth2/v1/keys"
            async with httpx.AsyncClient() as client:
                response = await client.get(jwks_url)
                response.raise_for_status()
                jwks = response.json()
            
            # Decode token
            payload = jwt.decode(
                token,
                jwks,
                algorithms=["RS256"],
                audience=self.okta_audience,
                issuer=f"https://{self.okta_domain}/oauth2/default"
            )
            
            token_data = TokenData(
                username=payload.get("sub"),
                email=payload.get("email"),
                full_name=payload.get("name"),
                okta_id=payload.get("sub")
            )
            
            return token_data
            
        except JWTError as e:
            logger.error("JWT validation failed", error=str(e))
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        except Exception as e:
            logger.error("Token verification failed", error=str(e))
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication failed",
                headers={"WWW-Authenticate": "Bearer"},
            )
    
    async def get_current_user(
        self,
        credentials: HTTPAuthorizationCredentials = Depends(security),
        db: AsyncSession = Depends(get_async_db)
    ) -> User:
        """Get current authenticated user"""
        token = credentials.credentials
        token_data = await self.verify_token(token)
        
        # Get or create user from database
        user = await self.get_or_create_user(db, token_data)
        
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Inactive user"
            )
        
        return user
    
    async def get_or_create_user(self, db: AsyncSession, token_data: TokenData) -> User:
        """Get existing user or create new one from Okta data"""
        from sqlalchemy import select
        
        # Try to find existing user
        stmt = select(User).where(User.okta_id == token_data.okta_id)
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        
        if user:
            # Update user info if needed
            if user.email != token_data.email or user.full_name != token_data.full_name:
                user.email = token_data.email
                user.full_name = token_data.full_name
                await db.commit()
            return user
        
        # Create new user
        user = User(
            email=token_data.email,
            username=token_data.username or token_data.email.split("@")[0],
            full_name=token_data.full_name,
            okta_id=token_data.okta_id,
            is_active=True
        )
        
        db.add(user)
        await db.commit()
        await db.refresh(user)
        
        logger.info("Created new user", user_id=str(user.id), email=user.email)
        return user

# Create auth service instance
auth_service = AuthService()

# Dependency for getting current user
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_async_db)
) -> User:
    """Dependency for getting current authenticated user"""
    return await auth_service.get_current_user(credentials, db)

# Dependency for getting current active user
async def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    """Dependency for getting current active user"""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user"
        )
    return current_user

# Dependency for getting current superuser
async def get_current_superuser(current_user: User = Depends(get_current_user)) -> User:
    """Dependency for getting current superuser"""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Not enough permissions"
        )
    return current_user
