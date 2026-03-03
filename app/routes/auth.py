"""
Authentication routes for user registration, login, and session management.

Implements production-grade authentication with:
- HTTP-only cookies for refresh tokens
- Token rotation on each refresh
- Session tracking and management
- Rate limiting on all endpoints
"""

import time
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user
from app.core.config import settings
from app.core.limiter import limiter
from app.core.security import (
    create_access_token,
    create_refresh_token,
    create_session,
    decode_token,
    get_active_sessions,
    get_session_by_token,
    hash_token,
    revoke_all_user_sessions,
    revoke_session,
)
from app.db.deps import get_db
from app.models.user import User
from app.models.session import Session as SessionModel
from app.schemas.user import UserCreate, UserLogin, LoginResponse
from app.services.auth_service import authenticate_user, create_user
import app.core.redis_client

# ------------------------------------------
# Router Configuration
# ------------------------------------------

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)
router = APIRouter(prefix="/auth", tags=["Auth"])


# ------------------------------------------
# Helper Functions
# ------------------------------------------

def _get_client_info(request: Request) -> tuple[str, str]:
    """Extract client information from request."""
    user_agent = request.headers.get("user-agent", "Unknown")
    ip_address = request.client.host if request.client else "Unknown"
    return user_agent, ip_address


def _set_refresh_token_cookie(response: Response, refresh_token: str) -> None:
    """
    Set refresh token as HTTP-only cookie with security flags.
    
    Security features:
    - httponly=True: Prevents JavaScript access (XSS protection)
    - secure=True: Only sent over HTTPS (production)
    - samesite="lax": CSRF protection
    - path="/auth": Scoped to auth endpoints only
    """
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=settings.is_production,  # HTTPS only in production
        samesite="lax",
        max_age=int(settings.REFRESH_TOKEN_EXPIRE_MINUTES * 60),
        path="/auth",
        domain=None,
    )


def _clear_refresh_token_cookie(response: Response) -> None:
    """Clear refresh token cookie."""
    response.delete_cookie(
        key="refresh_token",
        path="/auth",
        domain=None,
    )


# ------------------------------------------
# Authentication Endpoints
# ------------------------------------------

@router.post("/register")
@limiter.limit("5/minute")
async def register_user(
    request: Request,
    user: UserCreate,
    db: Session = Depends(get_db),
) -> dict:
    """
    Register a new user account.
    
    Args:
        request: FastAPI request object
        user: User registration data
        db: Database session
        
    Returns:
        User creation confirmation
        
    Raises:
        HTTPException: 400 if email already exists
    """
    # Check for existing user
    existing_user = db.query(User).filter(User.email == user.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this email already exists",
        )
    
    # Create user
    db_user = create_user(db, user)
    
    return {
        "message": "User created successfully",
        "email": db_user.email,
        "user_id": db_user.id,
    }


@router.post("/login", response_model=LoginResponse)
@limiter.limit("10/minute")
async def login_user(
    request: Request,
    user: UserLogin,
    db: Session = Depends(get_db),
    response: Response = None,
) -> dict:
    """
    Login and receive access + refresh tokens.
    
    Refresh token is set as HTTP-only cookie for security.
    Access token is returned in response body.
    
    Args:
        request: FastAPI request object
        user: User login credentials
        db: Database session
        response: FastAPI response object
        
    Returns:
        Access token and user info
        
    Raises:
        HTTPException: 401 for invalid credentials, 403 for inactive account
    """
    # Authenticate user
    db_user = authenticate_user(db, user.email, user.password)
    
    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )
    
    if not db_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive",
        )
    
    # Create tokens
    access_token = create_access_token({"sub": db_user.email})
    refresh_token = create_refresh_token({"sub": db_user.email})
    
    # Get client info for session tracking
    user_agent, ip_address = _get_client_info(request)
    
    # Create session record
    try:
        create_session(
            db=db,
            user=db_user,
            refresh_token=refresh_token,
            device_info=user_agent,
            ip_address=ip_address,
        )
    except Exception as e:
        # Log error but don't fail login - session tracking is secondary
        logger = logging.getLogger(__name__)
        logger.warning("Failed to create session: %s", str(e))
    
    # Set refresh token as secure HTTP-only cookie
    _set_refresh_token_cookie(response, refresh_token)
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": {
            "id": db_user.id,
            "email": db_user.email,
            "is_superuser": db_user.is_superuser,
        },
    }


@router.post("/refresh")
@limiter.limit("5/minute")
async def refresh_token(
    request: Request,
    db: Session = Depends(get_db),
    response: Response = None,
    refresh_token: Optional[str] = Body(None, embed=True),
) -> dict:
    """
    Refresh access token using refresh token.
    
    Implements token rotation: old refresh token is invalidated
    and a new one is issued.
    
    Args:
        request: FastAPI request object
        db: Database session
        response: FastAPI response object
        refresh_token: Token from cookie or request body
        
    Returns:
        New access token and refresh token
        
    Raises:
        HTTPException: 401 for invalid/expired token
    """
    # Get refresh token from cookie first, then from body
    if not refresh_token:
        refresh_token = request.cookies.get("refresh_token")
    
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token required. Please login again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Validate token
    payload = decode_token(refresh_token)
    
    if payload is None or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    email = payload.get("sub")
    if email is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token payload",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Get user
    user = db.query(User).filter(User.email == email).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Get current session
    session = get_session_by_token(db, refresh_token)
    
    # Check if session was revoked
    if session and session.is_revoked:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session was revoked. Please login again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # TOKEN ROTATION: Revoke old refresh token
    if session:
        revoke_session(db, session, reason="token_rotation")
    
    # Create new tokens
    new_access_token = create_access_token({"sub": user.email})
    new_refresh_token = create_refresh_token({"sub": user.email})
    
    # Create new session
    user_agent, ip_address = _get_client_info(request)
    try:
        create_session(
            db=db,
            user=user,
            refresh_token=new_refresh_token,
            device_info=user_agent,
            ip_address=ip_address,
        )
    except Exception:
        pass
    
    # Set new refresh token cookie
    _set_refresh_token_cookie(response, new_refresh_token)
    
    return {
        "access_token": new_access_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


@router.post("/logout")
@limiter.limit("5/minute")
async def logout_user(
    request: Request,
    db: Session = Depends(get_db),
    response: Response = None,
    token: Optional[str] = Depends(oauth2_scheme),
) -> dict:
    """
    Logout and revoke current session.
    
    This will:
    1. Blacklist the access token in Redis
    2. Revoke the refresh token session in database
    3. Clear the refresh token cookie
    
    Args:
        request: FastAPI request object
        db: Database session
        response: FastAPI response object
        token: Access token from Authorization header
        
    Returns:
        Logout confirmation
    """
    # Get refresh token from cookie
    refresh_token = request.cookies.get("refresh_token")
    
    # Revoke refresh token session if exists
    if refresh_token:
        session = get_session_by_token(db, refresh_token)
        if session:
            revoke_session(db, session, reason="user_logout")
        _clear_refresh_token_cookie(response)
    
    # Also blacklist access token if provided
    if token:
        try:
            payload = jwt.decode(
                token,
                settings.SECRET_KEY,
                algorithms=[settings.ALGORITHM],
                options={"verify_exp": False},
            )
            jti = payload.get("jti")
            if jti:
                exp_timestamp = payload.get("exp")
                if exp_timestamp:
                    now = int(time.time())
                    ttl = exp_timestamp - now
                    if ttl > 0:
                        app.core.redis_client.redis_client.setex(
                            f"bl_{jti}",
                            int(ttl),
                            "revoked",
                        )
        except JWTError:
            pass  # Invalid token, ignore
    
    return {"message": "Successfully logged out"}


@router.post("/logout/all")
@limiter.limit("3/minute")
async def logout_all_sessions(
    request: Request,
    db: Session = Depends(get_db),
    response: Response = None,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Logout from all sessions (all devices).
    
    This revokes ALL active sessions for the current user.
    Useful when:
    - Account compromise suspected
    - Password changed
    - Selling/giving away device
    
    Args:
        request: FastAPI request object
        db: Database session
        response: FastAPI response object
        current_user: Authenticated user
        
    Returns:
        Logout confirmation
    """
    # Revoke all sessions
    revoke_all_user_sessions(db, current_user, reason="logout_all_devices")
    
    # Clear cookie
    _clear_refresh_token_cookie(response)
    
    return {"message": "Logged out from all devices successfully"}


# ------------------------------------------
# Session Management Endpoints
# ------------------------------------------

@router.get("/sessions")
@limiter.limit("10/minute")
async def get_user_sessions(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Get list of all active sessions for current user.
    
    Returns device info, location (if available), and session timestamps.
    
    Args:
        request: FastAPI request object
        db: Database session
        current_user: Authenticated user
        
    Returns:
        List of active sessions
    """
    sessions = get_active_sessions(db, current_user)
    
    return {
        "sessions": [session.to_dict() for session in sessions],
        "total": len(sessions),
    }


@router.delete("/sessions/{session_id}")
@limiter.limit("5/minute")
async def revoke_session_endpoint(
    request: Request,
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Revoke a specific session (logout from specific device).
    
    Args:
        request: FastAPI request object
        session_id: ID of the session to revoke
        db: Database session
        current_user: Authenticated user
        
    Returns:
        Revocation confirmation
        
    Raises:
        HTTPException: 404 if session not found, 400 if current session
    """
    session = db.query(SessionModel).filter(
        SessionModel.id == session_id,
        SessionModel.user_id == current_user.id,
    ).first()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )
    
    # Don't allow revoking current session via this endpoint
    refresh_token = request.cookies.get("refresh_token")
    if refresh_token:
        current_session = get_session_by_token(db, refresh_token)
        if current_session and current_session.id == session_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot revoke current session. Use /auth/logout instead.",
            )
    
    # Revoke session
    revoke_session(db, session, reason="user_revoked")
    
    return {"message": f"Session {session_id} revoked successfully"}
