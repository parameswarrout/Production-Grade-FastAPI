"""
User management routes.

Provides endpoints for user profile management and admin operations.
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_superuser, get_current_active_user
from app.core.security import (
    get_active_sessions,
    hash_password,
    revoke_all_user_sessions,
    verify_password,
)
from app.db.deps import get_db
from app.models.user import User
from app.models.session import Session as SessionModel
from app.schemas.user import UserResponse, UserUpdate

# ------------------------------------------
# Router Configuration
# ------------------------------------------

router = APIRouter(prefix="/users", tags=["Users"])


# ------------------------------------------
# User Profile Endpoints
# ------------------------------------------

@router.get("/me", response_model=UserResponse)
def read_users_me(current_user: User = Depends(get_current_active_user)) -> User:
    """Get current logged-in user profile."""
    return current_user


@router.patch("/me", response_model=UserResponse)
def update_user_me(
    user_in: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> User:
    """
    Update current logged-in user profile.
    
    Args:
        user_in: Update data
        db: Database session
        current_user: Authenticated user
        
    Returns:
        Updated user object
        
    Raises:
        HTTPException: 400 if email already exists
    """
    if user_in.email is not None and user_in.email != current_user.email:
        user_with_email = db.query(User).filter(User.email == user_in.email).first()
        if user_with_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User with this email already exists",
            )
        current_user.email = user_in.email
    
    if user_in.password is not None:
        current_user.hashed_password = hash_password(user_in.password)
    
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    
    return current_user


@router.post("/me/change-password", response_model=dict)
def change_password(
    old_password: str,
    new_password: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Change password for current user.
    
    This will:
    1. Verify old password
    2. Set new password
    3. Revoke all sessions (force re-login on all devices)
    
    Security best practice: After password change, all sessions are invalidated.
    
    Args:
        old_password: Current password
        new_password: New password
        db: Database session
        current_user: Authenticated user
        
    Returns:
        Confirmation message
        
    Raises:
        HTTPException: 400 if old password is incorrect
    """
    # Verify old password
    if not verify_password(old_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    
    # Set new password
    current_user.hashed_password = hash_password(new_password)
    
    # Revoke all sessions for security
    revoke_all_user_sessions(db, current_user, reason="password_change")
    
    db.add(current_user)
    db.commit()
    
    return {
        "message": "Password changed successfully. Please login again on all devices.",
        "all_sessions_revoked": True,
    }


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_user_me(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> None:
    """
    Delete current logged-in user account.
    
    Revokes all sessions before deletion.
    """
    # Revoke all sessions first
    revoke_all_user_sessions(db, current_user, reason="account_deleted")
    
    db.delete(current_user)
    db.commit()


# ------------------------------------------
# User Session Management Endpoints
# ------------------------------------------

@router.get("/me/sessions", response_model=List[dict])
def get_my_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> List[dict]:
    """
    Get all active sessions for current user.

    Shows device info, IP addresses, and login times for security monitoring.

    Args:
        db: Database session
        current_user: Authenticated user

    Returns:
        List of active sessions
    """
    sessions = get_active_sessions(db, current_user)
    return [session.to_dict() for session in sessions]


@router.delete("/me/sessions/all", status_code=status.HTTP_204_NO_CONTENT)
def revoke_all_my_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> None:
    """
    Logout from all other devices (keep current session).

    Useful when you suspect unauthorized access or lost a device.

    Args:
        db: Database session
        current_user: Authenticated user
    """
    revoke_all_user_sessions(db, current_user, reason="user_revoked_all")


@router.delete("/me/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_my_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> None:
    """
    Revoke a specific session (logout from specific device).

    Cannot revoke the current session - use /auth/logout for that.

    Args:
        session_id: Session ID to revoke
        db: Database session
        current_user: Authenticated user

    Raises:
        HTTPException: 404 if session not found
    """
    from app.core.security import revoke_session

    session = db.query(SessionModel).filter(
        SessionModel.id == session_id,
        SessionModel.user_id == current_user.id,
    ).first()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    if session.is_active:
        revoke_session(db, session, reason="user_revoked")


# ------------------------------------------
# Admin User Management Endpoints
# ------------------------------------------

@router.get("", response_model=List[UserResponse])
def read_users(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_superuser),
) -> List[User]:
    """
    List all users (Admin only).
    
    Args:
        skip: Number of records to skip
        limit: Maximum number of records to return
        db: Database session
        current_user: Authenticated superuser
        
    Returns:
        List of users
    """
    users = db.query(User).offset(skip).limit(limit).all()
    return users


@router.get("/{user_id}", response_model=UserResponse)
def read_user_by_id(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> User:
    """
    Get a specific user by id.
    
    Regular users can only fetch themselves.
    Superusers can fetch any user.
    
    Args:
        user_id: User ID to fetch
        db: Database session
        current_user: Authenticated user
        
    Returns:
        User object
        
    Raises:
        HTTPException: 404 if user not found, 403 if insufficient privileges
    """
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    # Ensure regular users can only fetch themselves
    if user.id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The user doesn't have enough privileges",
        )
    
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_superuser),
) -> None:
    """
    Delete any user (Admin only).
    
    Admins cannot delete their own profile via this endpoint.
    Use /users/me for self-deletion.
    
    Args:
        user_id: User ID to delete
        db: Database session
        current_user: Authenticated superuser
        
    Raises:
        HTTPException: 404 if user not found, 400 if trying to delete self
    """
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    if user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admins cannot delete their own profile this way. Use /users/me.",
        )
    
    # Revoke all sessions before deleting
    revoke_all_user_sessions(db, user, reason="account_deleted")
    
    db.delete(user)
    db.commit()
