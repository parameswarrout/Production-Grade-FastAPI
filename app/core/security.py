"""
Security module for authentication and authorization.

Provides password hashing, JWT token management, and session tracking.
"""

import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Dict, Optional

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHash
from jose import JWTError, jwt
from sqlalchemy.orm import Session

import app.core.redis_client
from app.core.config import settings
from app.models.session import Session as SessionModel
from app.models.user import User

# ------------------------------------------
# Argon2 Password Hasher Configuration
# ------------------------------------------

# Using Argon2id - the recommended variant for password hashing
# time_cost: Number of iterations (higher = more secure but slower)
# memory_cost: Memory usage in KiB
# parallelism: Number of parallel threads
ph = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MB
    parallelism=4,
    hash_len=32,
)


# ------------------------------------------
# Password Hashing Functions
# ------------------------------------------

def hash_password(password: str) -> str:
    """
    Hash password using Argon2id.
    
    Args:
        password: Plain text password
        
    Returns:
        Hashed password string
        
    Security:
        - Uses Argon2id (winner of Password Hashing Competition)
        - Automatic salt generation
        - Memory-hard function (resistant to GPU/ASIC attacks)
    """
    return ph.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify password against hash.
    
    Args:
        plain_password: Plain text password to verify
        hashed_password: Stored hash to verify against
        
    Returns:
        True if password matches, False otherwise
        
    Security:
        - Constant-time comparison (prevents timing attacks)
        - Automatic hash format detection
    """
    try:
        # Check if hash needs rehashing (parameters updated)
        if ph.check_needs_rehash(hashed_password):
            # In production, you might want to update the hash here
            pass
        return ph.verify(hashed_password, plain_password)
    except (VerifyMismatchError, InvalidHash):
        return False


# ------------------------------------------
# Token Hashing (for Secure Storage)
# ------------------------------------------

def hash_token(token: str) -> str:
    """
    Hash token for secure database storage.
    
    Uses SHA-256 for fast hashing (tokens are already cryptographically secure).
    
    Args:
        token: Plain text token
        
    Returns:
        Hexadecimal hash string
    """
    return hashlib.sha256(token.encode()).hexdigest()


# ------------------------------------------
# JWT Token Management
# ------------------------------------------

def create_token(data: Dict[str, Any], expires_delta: timedelta) -> str:
    """
    Create a JWT token with expiration and unique identifier.
    
    Args:
        data: Payload data to encode
        expires_delta: Token expiration duration
        
    Returns:
        Encoded JWT token string
        
    Token Claims:
        - exp: Expiration time
        - iat: Issued at time
        - jti: Unique token identifier (for revocation)
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + expires_delta
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "jti": str(uuid.uuid4()),  # Unique token ID for blacklist tracking
    })
    
    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    
    return encoded_jwt


def create_access_token(data: Dict[str, Any]) -> str:
    """
    Create short-lived access token.
    
    Args:
        data: Payload data (should include 'sub' with user email)
        
    Returns:
        Encoded access token
        
    Usage:
        token = create_access_token({"sub": user.email})
    """
    data = {**data, "type": "access"}
    return create_token(
        data,
        timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )


def create_refresh_token(data: Dict[str, Any]) -> str:
    """
    Create long-lived refresh token.
    
    Args:
        data: Payload data (should include 'sub' with user email)
        
    Returns:
        Encoded refresh token
        
    Usage:
        token = create_refresh_token({"sub": user.email})
    """
    data = {**data, "type": "refresh"}
    return create_token(
        data,
        timedelta(minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES),
    )


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Decode and validate JWT token.
    
    Args:
        token: JWT token string
        
    Returns:
        Token payload if valid, None otherwise
        
    Validation:
        - Signature verification
        - Expiration check
        - Subject presence check
        - Blacklist check (via Redis)
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        
        # Ensure subject exists
        if payload.get("sub") is None:
            return None
        
        # Check blacklist (Redis)
        jti = payload.get("jti")
        if jti and _is_token_blacklisted(jti):
            return None
        
        return payload
        
    except (JWTError, KeyError):
        return None


@lru_cache(maxsize=1024)
def _is_token_blacklisted(jti: str) -> bool:
    """
    Check if token JTI is blacklisted in Redis.
    
    Uses LRU cache to reduce Redis lookups for repeated checks.
    
    Args:
        jti: Token unique identifier
        
    Returns:
        True if blacklisted, False otherwise
    """
    try:
        is_blacklisted = app.core.redis_client.redis_client.get(f"bl_{jti}")
        return is_blacklisted is not None
    except Exception:
        return False


# ------------------------------------------
# Session Management
# ------------------------------------------

def create_session(
    db: Session,
    user: User,
    refresh_token: str,
    device_info: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> SessionModel:
    """
    Create a new session record in the database.
    
    Args:
        db: Database session
        user: User object
        refresh_token: Refresh token string
        device_info: User-Agent string
        ip_address: Client IP address
        
    Returns:
        Created session object
    """
    payload = decode_token(refresh_token)
    if not payload:
        raise ValueError("Invalid refresh token")
    
    token_jti = payload.get("jti")
    # Convert to naive datetime for SQLite compatibility
    exp_timestamp = payload.get("exp")
    expires_at = datetime.utcfromtimestamp(exp_timestamp)
    
    # Parse user agent
    device_type, browser, os = _parse_user_agent(device_info)
    
    session = SessionModel(
        user_id=user.id,
        refresh_token_hash=hash_token(refresh_token),
        token_jti=token_jti,
        device_info=device_info,
        device_type=device_type,
        browser=browser,
        os=os,
        ip_address=ip_address,
        expires_at=expires_at,
    )
    
    db.add(session)
    db.commit()
    db.refresh(session)
    
    return session


def get_session_by_token(db: Session, refresh_token: str) -> Optional[SessionModel]:
    """
    Get session by refresh token.
    
    Args:
        db: Database session
        refresh_token: Refresh token string
        
    Returns:
        Session object if found, None otherwise
    """
    payload = decode_token(refresh_token)
    if not payload:
        return None
    
    token_jti = payload.get("jti")
    if not token_jti:
        return None
    
    return db.query(SessionModel).filter(SessionModel.token_jti == token_jti).first()


def revoke_session(
    db: Session,
    session: SessionModel,
    reason: str = "user_logout",
) -> None:
    """
    Revoke a session (logout).
    
    Args:
        db: Database session
        session: Session object to revoke
        reason: Reason for revocation
        
    Side Effects:
        - Adds JTI to Redis blacklist
        - Commits database transaction
    """
    session.is_revoked = True
    session.revoked_at = datetime.utcnow()
    session.revoke_reason = reason
    
    # Add JTI to Redis blacklist for remaining TTL
    # Use naive datetime for SQLite compatibility
    now = datetime.utcnow()
    expires_at = session.expires_at
    # If expires_at is timezone-aware, convert to naive UTC
    if expires_at.tzinfo is not None:
        expires_at = expires_at.replace(tzinfo=None)
    
    ttl = int((expires_at - now).total_seconds())
    
    if ttl > 0:
        app.core.redis_client.redis_client.setex(
            f"bl_{session.token_jti}",
            ttl,
            "revoked",
        )
    
    db.commit()


def revoke_all_user_sessions(
    db: Session,
    user: User,
    reason: str = "password_change",
) -> int:
    """
    Revoke all sessions for a user.
    
    Args:
        db: Database session
        user: User object
        reason: Reason for revocation
        
    Returns:
        Number of sessions revoked
    """
    sessions = (
        db.query(SessionModel)
        .filter(SessionModel.user_id == user.id, SessionModel.is_revoked == False)
        .all()
    )
    
    revoked_count = 0
    for session in sessions:
        revoke_session(db, session, reason)
        revoked_count += 1
    
    return revoked_count


def get_active_sessions(db: Session, user: User) -> list[SessionModel]:
    """
    Get all active sessions for a user.
    
    Args:
        db: Database session
        user: User object
        
    Returns:
        List of active session objects
    """
    # Use naive datetime for SQLite compatibility
    now = datetime.utcnow()
    return (
        db.query(SessionModel)
        .filter(
            SessionModel.user_id == user.id,
            SessionModel.is_revoked == False,
            SessionModel.expires_at > now,
        )
        .all()
    )


def cleanup_expired_sessions(db: Session) -> int:
    """
    Delete expired sessions from database.
    
    Should be called periodically (e.g., daily cron job).
    
    Args:
        db: Database session
        
    Returns:
        Number of sessions deleted
    """
    deleted = (
        db.query(SessionModel)
        .filter(SessionModel.expires_at < datetime.now(timezone.utc))
        .delete(synchronize_session=False)
    )
    db.commit()
    return deleted


# ------------------------------------------
# User Agent Parser
# ------------------------------------------

@lru_cache(maxsize=512)
def _parse_user_agent(user_agent: Optional[str]) -> tuple[str, str, str]:
    """
    Parse User-Agent string to extract device/browser/OS.
    
    Uses LRU cache for performance (same UA parsed once).
    
    Args:
        user_agent: User-Agent header string
        
    Returns:
        Tuple of (device_type, browser, os)
    """
    if not user_agent:
        return ("unknown", "unknown", "unknown")
    
    ua_lower = user_agent.lower()
    
    # Detect device type
    if "mobile" in ua_lower or ("android" in ua_lower and "mobile" in ua_lower):
        device_type = "mobile"
    elif "tablet" in ua_lower or "ipad" in ua_lower:
        device_type = "tablet"
    else:
        device_type = "desktop"
    
    # Detect browser
    if "firefox" in ua_lower:
        browser = "Firefox"
    elif "edg" in ua_lower:
        browser = "Edge"
    elif "chrome" in ua_lower:
        browser = "Chrome"
    elif "safari" in ua_lower:
        browser = "Safari"
    elif "opera" in ua_lower or "opr" in ua_lower:
        browser = "Opera"
    else:
        browser = "Unknown"
    
    # Detect OS
    if "windows" in ua_lower:
        os_name = "Windows"
    elif "mac os" in ua_lower or "macos" in ua_lower:
        os_name = "macOS"
    elif "linux" in ua_lower:
        os_name = "Linux"
    elif "android" in ua_lower:
        os_name = "Android"
    elif "ios" in ua_lower or "iphone" in ua_lower or "ipad" in ua_lower:
        os_name = "iOS"
    else:
        os_name = "Unknown"
    
    return (device_type, browser, os_name)
