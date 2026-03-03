from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import relationship

from app.db.session import Base


class Session(Base):
    """
    Tracks active user sessions for enhanced security and session management.
    
    Features:
    - Track which devices/browsers are logged in
    - Allow users to revoke specific sessions
    - Force logout from all devices
    - Monitor suspicious activity (multiple locations, etc.)
    """
    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Token tracking
    refresh_token_hash = Column(String, nullable=False, index=True)  # Store hashed token for security
    token_jti = Column(String, unique=True, index=True, nullable=False)  # JWT ID for blacklist tracking
    
    # Session metadata
    device_info = Column(String, nullable=True)  # User-Agent string
    device_type = Column(String, nullable=True)  # "desktop", "mobile", "tablet"
    browser = Column(String, nullable=True)  # "Chrome", "Firefox", etc.
    os = Column(String, nullable=True)  # "Windows", "macOS", "iOS", etc.
    
    ip_address = Column(String, nullable=True)  # Client IP address
    country = Column(String, nullable=True)  # Geolocation (optional, can be added via IP lookup)
    city = Column(String, nullable=True)
    
    # Session status
    is_revoked = Column(Boolean, default=False, nullable=False, index=True)
    revoked_at = Column(DateTime, nullable=True)
    revoke_reason = Column(String, nullable=True)  # "user_logout", "password_change", "suspicious_activity"
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now(), nullable=False, index=True)
    expires_at = Column(DateTime, nullable=False)
    last_used_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationship
    user = relationship("User", back_populates="sessions")
    
    @property
    def is_expired(self) -> bool:
        """Check if session has expired."""
        return datetime.utcnow() > self.expires_at
    
    @property
    def is_active(self) -> bool:
        """Check if session is active (not revoked and not expired)."""
        return not self.is_revoked and not self.is_expired
    
    def to_dict(self) -> dict:
        """Convert session to dictionary for API responses."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "device_info": self.device_info,
            "device_type": self.device_type,
            "browser": self.browser,
            "os": self.os,
            "ip_address": self.ip_address,
            "country": self.country,
            "city": self.city,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "last_used_at": self.last_used_at.isoformat() if self.last_used_at else None,
            "is_active": self.is_active,
        }
