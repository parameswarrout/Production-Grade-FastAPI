"""
Redis client configuration for session management and caching.

Provides a synchronous Redis connection pool with proper error handling
and connection health checks.
"""

import logging
from typing import Optional

import redis
from redis.exceptions import ConnectionError, TimeoutError, RedisError

from app.core.config import settings

# ------------------------------------------
# Logging Setup
# ------------------------------------------

logger = logging.getLogger(__name__)


# ------------------------------------------
# Redis Connection Pool Configuration
# ------------------------------------------

# Connection pool settings for production efficiency
REDIS_POOL_CONFIG = {
    "max_connections": 50,  # Maximum connections in the pool
    "socket_timeout": 5.0,  # Socket timeout in seconds
    "socket_connect_timeout": 5.0,  # Connection timeout in seconds
    "retry_on_timeout": True,  # Retry on timeout
    "health_check_interval": 30,  # Health check interval in seconds
    "decode_responses": True,  # Decode responses to strings
}


# ------------------------------------------
# Redis Client Initialization
# ------------------------------------------

def create_redis_client() -> Optional[redis.Redis]:
    """
    Create and configure Redis client with connection pool.
    
    Returns:
        Redis client instance or None if connection fails
    """
    try:
        redis_pool = redis.ConnectionPool.from_url(
            settings.REDIS_URL,
            **REDIS_POOL_CONFIG,
        )
        
        client = redis.Redis(connection_pool=redis_pool)
        
        # Test connection
        client.ping()
        logger.info("Redis client initialized successfully")
        return client
        
    except ConnectionError as e:
        logger.warning("Redis connection failed: %s. Session management disabled.", str(e))
        return None
    except Exception as e:
        logger.error("Unexpected error initializing Redis: %s", str(e))
        return None


# Create global Redis client
redis_client = create_redis_client()


# ------------------------------------------
# Dependency Injector
# ------------------------------------------

def get_redis() -> redis.Redis:
    """
    Get Redis client instance for dependency injection.
    
    Returns:
        Redis client instance
        
    Raises:
        RuntimeError: If Redis is not available
    """
    if redis_client is None:
        raise RuntimeError("Redis is not available")
    return redis_client


# ------------------------------------------
# Health Check Functions
# ------------------------------------------

def check_redis_connection() -> bool:
    """
    Check if Redis connection is healthy.
    
    Returns:
        bool: True if connection is successful, False otherwise
    """
    if redis_client is None:
        return False
    
    try:
        return redis_client.ping()
    except (ConnectionError, TimeoutError, RedisError):
        return False


def get_redis_info() -> dict:
    """
    Get Redis server information.
    
    Returns:
        dict: Redis server info or error message
    """
    if redis_client is None:
        return {"status": "unavailable", "message": "Redis client not initialized"}
    
    try:
        info = redis_client.info()
        return {
            "status": "connected",
            "version": info.get("redis_version", "unknown"),
            "mode": info.get("redis_mode", "unknown"),
            "connected_clients": info.get("connected_clients", 0),
            "used_memory": info.get("used_memory_human", "unknown"),
            "uptime": info.get("uptime_in_seconds", 0),
        }
    except (ConnectionError, TimeoutError, RedisError) as e:
        return {"status": "error", "message": str(e)}


# ------------------------------------------
# Utility Functions
# ------------------------------------------

def set_key(
    key: str,
    value: str,
    expire: int = None,
    nx: bool = False,
    xx: bool = False,
) -> bool:
    """
    Set a Redis key with optional expiration.
    
    Args:
        key: Redis key
        value: Value to store
        expire: Expiration time in seconds (optional)
        nx: Only set if key doesn't exist
        xx: Only set if key exists
        
    Returns:
        bool: True if successful, False otherwise
    """
    if redis_client is None:
        return False
    
    try:
        return redis_client.set(key, value, ex=expire, nx=nx, xx=xx)
    except (ConnectionError, TimeoutError, RedisError) as e:
        logger.error("Redis SET error: %s", str(e))
        return False


def get_key(key: str) -> str:
    """
    Get a Redis key value.
    
    Args:
        key: Redis key
        
    Returns:
        str: Value or None if not found
    """
    if redis_client is None:
        return None
    
    try:
        return redis_client.get(key)
    except (ConnectionError, TimeoutError, RedisError) as e:
        logger.error("Redis GET error: %s", str(e))
        return None


def delete_key(key: str) -> int:
    """
    Delete a Redis key.
    
    Args:
        key: Redis key
        
    Returns:
        int: Number of keys deleted
    """
    if redis_client is None:
        return 0
    
    try:
        return redis_client.delete(key)
    except (ConnectionError, TimeoutError, RedisError) as e:
        logger.error("Redis DELETE error: %s", str(e))
        return 0


def setex_key(key: str, ttl: int, value: str) -> bool:
    """
    Set a Redis key with expiration time.
    
    Args:
        key: Redis key
        ttl: Time to live in seconds
        value: Value to store
        
    Returns:
        bool: True if successful, False otherwise
    """
    if redis_client is None:
        return False
    
    try:
        return redis_client.setex(key, ttl, value)
    except (ConnectionError, TimeoutError, RedisError) as e:
        logger.error("Redis SETEX error: %s", str(e))
        return False
