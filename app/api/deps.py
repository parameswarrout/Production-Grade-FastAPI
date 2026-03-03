"""
API dependencies for authentication and authorization.

Provides dependency injectors for:
- Current user retrieval
- Active user verification
- Superuser verification
"""

from functools import lru_cache
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db.deps import get_db
from app.db.session import check_database_connection
from app.models.user import User

# ------------------------------------------
# OAuth2 Scheme Configuration
# ------------------------------------------

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/auth/login",
    auto_error=False,  # Return None instead of raising 401
)


# ------------------------------------------
# User Dependency Injectors
# ------------------------------------------

def get_current_user(
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(oauth2_scheme),
) -> User:
    """
    Get current authenticated user from JWT token.
    
    Args:
        db: Database session
        token: JWT token from Authorization header
        
    Returns:
        User object
        
    Raises:
        HTTPException: 401 if token is invalid or missing
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    if token is None:
        raise credentials_exception
    
    payload = decode_token(token)
    if payload is None:
        raise credentials_exception
    
    email: str = payload.get("sub")
    if email is None:
        raise credentials_exception
    
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise credentials_exception
    
    return user


def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Get current active user.
    
    Args:
        current_user: Authenticated user
        
    Returns:
        User object
        
    Raises:
        HTTPException: 403 if user is inactive
    """
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user",
        )
    return current_user


def get_current_active_superuser(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """
    Get current active superuser.
    
    Args:
        current_user: Active user
        
    Returns:
        User object with superuser privileges
        
    Raises:
        HTTPException: 403 if user is not a superuser
    """
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The user doesn't have enough privileges",
        )
    return current_user


def get_current_active_user_optional(
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(oauth2_scheme),
) -> Optional[User]:
    """
    Get current user if authenticated, None otherwise.
    
    Useful for endpoints that work for both authenticated
    and anonymous users.
    
    Args:
        db: Database session
        token: JWT token from Authorization header
        
    Returns:
        User object if authenticated, None otherwise
    """
    if token is None:
        return None
    
    payload = decode_token(token)
    if payload is None:
        return None
    
    email: str = payload.get("sub")
    if email is None:
        return None
    
    user = db.query(User).filter(User.email == email).first()
    if user is None or not user.is_active:
        return None
    
    return user


# ------------------------------------------
# Health Check Functions
# ------------------------------------------

@lru_cache(maxsize=1)
def check_database_connection() -> bool:
    """
    Check if database connection is healthy.
    
    Uses LRU cache to prevent excessive connection attempts.
    Cache expires when application restarts.
    
    Returns:
        bool: True if connection is successful, False otherwise
    """
    from app.db.session import check_database_connection as _check
    
    try:
        return _check()
    except Exception:
        return False
