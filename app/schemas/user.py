"""
Pydantic schemas for request/response validation.

Uses Pydantic v2 with field validators and proper type hints.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# ------------------------------------------
# User Schemas
# ------------------------------------------

class UserCreate(BaseModel):
    """Schema for user registration."""
    
    email: EmailStr = Field(
        ...,
        description="User email address",
        examples=["user@example.com"],
    )
    password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="Password (min 8 characters)",
        examples=["SecurePass123!"],
    )
    
    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        """Validate password has minimum complexity."""
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.islower() for c in v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        return v


class UserLogin(BaseModel):
    """Schema for user login."""
    
    email: EmailStr = Field(
        ...,
        description="User email address",
    )
    password: str = Field(
        ...,
        description="User password",
    )


class UserUpdate(BaseModel):
    """Schema for updating user profile."""
    
    email: Optional[EmailStr] = Field(
        None,
        description="New email address",
    )
    password: Optional[str] = Field(
        None,
        min_length=8,
        max_length=128,
        description="New password (min 8 characters)",
    )
    
    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: Optional[str]) -> Optional[str]:
        """Validate password has minimum complexity."""
        if v is None:
            return v
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.islower() for c in v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        return v


class UserResponse(BaseModel):
    """Schema for user response."""
    
    id: int
    email: EmailStr
    is_active: bool
    is_superuser: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    
    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------
# Token Schemas
# ------------------------------------------

class Token(BaseModel):
    """Schema for access token response."""
    
    access_token: str
    token_type: str = Field(default="bearer", description="Token type")
    expires_in: int = Field(..., description="Token expiration time in seconds")


class TokenRefresh(BaseModel):
    """Schema for refresh token request."""
    
    refresh_token: Optional[str] = Field(
        None,
        description="Refresh token (can also be provided via cookie)",
    )


class LoginResponse(BaseModel):
    """Schema for login response."""
    
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: dict


# ------------------------------------------
# Session Schemas
# ------------------------------------------

class SessionResponse(BaseModel):
    """Schema for session information."""
    
    id: int
    user_id: int
    device_info: Optional[str] = None
    device_type: Optional[str] = None
    browser: Optional[str] = None
    os: Optional[str] = None
    ip_address: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    created_at: datetime
    expires_at: datetime
    last_used_at: datetime
    is_active: bool
    
    model_config = ConfigDict(from_attributes=True)


class SessionsListResponse(BaseModel):
    """Schema for list of sessions."""
    
    sessions: list[SessionResponse]
    total: int


# ------------------------------------------
# Password Change Schema
# ------------------------------------------

class PasswordChange(BaseModel):
    """Schema for password change request."""
    
    old_password: str = Field(..., description="Current password")
    new_password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="New password (min 8 characters)",
    )
    
    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        """Validate password has minimum complexity."""
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.islower() for c in v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        return v
