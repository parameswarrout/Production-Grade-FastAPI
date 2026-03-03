"""
Application entry point for Production-Grade FastAPI.

This module initializes the FastAPI application with all necessary
configuration, middlewares, exception handlers, and routes.
"""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.deps import check_database_connection
from app.core.config import settings
from app.core.exceptions import add_exception_handlers
from app.core.limiter import limiter
from app.core.logging import setup_logging
from app.core.middleware import setup_middlewares
from app.core.redis_client import check_redis_connection, redis_client
from app.routes import auth, users

# ------------------------------------------
# Setup Logging
# ------------------------------------------

logger = setup_logging()


# ------------------------------------------
# Lifespan Context Manager
# ------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    """
    Application lifespan manager for startup and shutdown events.
    
    Handles:
    - Database connection verification
    - Redis connection verification
    - Resource cleanup on shutdown
    """
    # Startup
    logger.info("=" * 60)
    logger.info("Starting Production-Grade FastAPI Application")
    logger.info("=" * 60)
    
    # Log configuration
    logger.info("Environment: %s", "Development" if settings.DEBUG else "Production")
    logger.info("Debug Mode: %s", settings.DEBUG)
    logger.info("Log Level: %s", settings.LOG_LEVEL)
    
    # Check database connection
    try:
        if check_database_connection():
            logger.info("✓ Database connection established")
        else:
            logger.error("✗ Database connection failed")
    except Exception as e:
        logger.error("✗ Database connection error: %s", str(e))
    
    # Check Redis connection
    try:
        if check_redis_connection():
            logger.info("✓ Redis connection established")
        else:
            logger.warning("✗ Redis connection failed - session management disabled")
    except Exception as e:
        logger.warning("✗ Redis connection error: %s", str(e))
    
    logger.info("=" * 60)
    logger.info("Application started successfully")
    logger.info("=" * 60)
    
    yield
    
    # Shutdown
    logger.info("Shutting down application...")
    
    # Close Redis connection
    try:
        redis_client.close()
        logger.info("✓ Redis connection closed")
    except Exception as e:
        logger.error("✗ Error closing Redis connection: %s", str(e))
    
    logger.info("Application shutdown complete")


# ------------------------------------------
# Create FastAPI Application
# ------------------------------------------

app = FastAPI(
    title="Production-Grade FastAPI",
    description="""
## Production-Grade FastAPI Backend

A production-ready FastAPI backend with enterprise-grade features:

### 🔐 Authentication & Authorization
- JWT-based authentication with access and refresh tokens
- Token rotation for enhanced security
- HTTP-only cookies for refresh tokens
- Session tracking and management

### 🛡️ Security Features
- Rate limiting per endpoint
- CORS protection
- Input validation with Pydantic
- Password hashing with Argon2

### 📊 Monitoring & Observability
- Structured logging
- Prometheus metrics
- Health check endpoints
- Request tracing

### 🗄️ Database
- PostgreSQL with SQLAlchemy ORM
- Alembic migrations
- Connection pooling

## API Endpoints

### Authentication
- **POST** `/auth/register` - Register new user
- **POST** `/auth/login` - Login
- **POST** `/auth/refresh` - Refresh access token
- **POST** `/auth/logout` - Logout
- **POST** `/auth/logout/all` - Logout from all devices
- **GET** `/auth/sessions` - Get active sessions
- **DELETE** `/auth/sessions/{id}` - Revoke session

### Users
- **GET** `/users/me` - Get current user
- **PATCH** `/users/me` - Update current user
- **POST** `/users/me/change-password` - Change password
- **DELETE** `/users/me` - Delete account
- **GET** `/users/me/sessions` - Get my sessions
- **DELETE** `/users/me/sessions/all` - Logout all devices
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# ------------------------------------------
# Configure Rate Limiter
# ------------------------------------------

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ------------------------------------------
# Setup Middlewares
# ------------------------------------------

setup_middlewares(app)

# Add Trusted Host middleware (production security)
if settings.is_production:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.cors_origins_list if settings.cors_origins_list != ["*"] else None,
    )

# ------------------------------------------
# Setup Exception Handlers
# ------------------------------------------

add_exception_handlers(app)

# ------------------------------------------
# Setup Prometheus Metrics
# ------------------------------------------

if not settings.DEBUG:
    Instrumentator(
        should_group_status_codes=True,
        should_ignore_untemplated=True,
        should_respect_env_var=True,
        env_var_name="PROMETHEUS_DISABLED",
    ).instrument(app).expose(app, endpoint="/metrics", tags=["Monitoring"])
    logger.info("Prometheus metrics enabled at /metrics")

# ------------------------------------------
# Include Routers
# ------------------------------------------

app.include_router(auth.router)
app.include_router(users.router)

# ------------------------------------------
# Health Check Endpoints
# ------------------------------------------

@app.get("/", tags=["Health"])
async def root() -> dict:
    """
    Root endpoint - Health check.
    
    Returns:
        dict: Status message
    """
    logger.debug("Root endpoint accessed")
    return {"message": "FastAPI Backend Running", "status": "healthy"}


@app.get("/health", tags=["Health"])
async def health_check() -> dict:
    """
    Comprehensive health check endpoint.
    
    Checks:
    - Application status
    - Database connection
    - Redis connection
    
    Returns:
        dict: Health status of all components
    """
    health_status = {
        "status": "healthy",
        "database": "unknown",
        "redis": "unknown",
    }
    
    # Check database
    try:
        if check_database_connection():
            health_status["database"] = "healthy"
        else:
            health_status["database"] = "unhealthy"
            health_status["status"] = "degraded"
    except Exception as e:
        health_status["database"] = f"error: {str(e)}"
        health_status["status"] = "unhealthy"
    
    # Check Redis
    try:
        if check_redis_connection():
            health_status["redis"] = "healthy"
        else:
            health_status["redis"] = "unhealthy"
            health_status["status"] = "degraded"
    except Exception as e:
        health_status["redis"] = f"error: {str(e)}"
        health_status["status"] = "unhealthy"
    
    return health_status


@app.get("/health/db", tags=["Health"])
async def database_health() -> dict:
    """
    Database health check endpoint.
    
    Returns:
        dict: Database connection status
    """
    try:
        if check_database_connection():
            return {"status": "healthy", "service": "database"}
        else:
            return {"status": "unhealthy", "service": "database"}
    except Exception as e:
        return {"status": "error", "service": "database", "error": str(e)}


@app.get("/health/redis", tags=["Health"])
async def redis_health() -> dict:
    """
    Redis health check endpoint.
    
    Returns:
        dict: Redis connection status
    """
    try:
        if check_redis_connection():
            return {"status": "healthy", "service": "redis"}
        else:
            return {"status": "unhealthy", "service": "redis"}
    except Exception as e:
        return {"status": "error", "service": "redis", "error": str(e)}


@app.get("/error", include_in_schema=False, tags=["Testing"])
async def error_endpoint() -> None:
    """
    Test endpoint for error handling and logging.
    
    Raises:
        ValueError: Test error for verification
    """
    logger.warning("Test error endpoint accessed")
    raise ValueError("This is a test error to verify logging and exception handlers.")


# ------------------------------------------
# Application Info Endpoint
# ------------------------------------------

@app.get("/info", tags=["Monitoring"])
async def application_info() -> dict:
    """
    Get application information.
    
    Returns:
        dict: Application metadata and configuration
    """
    return {
        "name": "Production-Grade FastAPI",
        "version": "1.0.0",
        "environment": "development" if settings.DEBUG else "production",
        "debug": settings.DEBUG,
        "log_level": settings.LOG_LEVEL,
        "docs_url": "/docs",
        "redoc_url": "/redoc",
        "openapi_url": "/openapi.json",
    }
