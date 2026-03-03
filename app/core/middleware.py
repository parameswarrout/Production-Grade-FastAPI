"""
Middleware configuration for the FastAPI application.

Provides request logging, CORS, compression, and security middlewares.
"""

import logging
import time
import uuid
from typing import Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings

logger = logging.getLogger(__name__)


# ------------------------------------------
# Request Logging Middleware
# ------------------------------------------

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware for logging HTTP requests with unique request IDs.
    
    Features:
    - Generates unique request ID for tracing
    - Logs request method, path, and timing
    - Adds custom headers (X-Request-ID, X-Process-Time)
    - Logs response status and errors
    """
    
    async def dispatch(
        self,
        request: Request,
        call_next: Callable,
    ) -> Response:
        """Process request and add logging."""
        # Generate unique request ID
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        
        # Record start time
        start_time = time.perf_counter()
        
        # Log incoming request
        logger.info(
            "Incoming request %s: %s %s",
            request_id,
            request.method,
            request.url.path,
        )
        
        try:
            # Process request
            response = await call_next(request)
            
            # Calculate processing time
            process_time = time.perf_counter() - start_time
            
            # Add custom headers
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Process-Time"] = f"{process_time:.4f}s"
            
            # Log completed request
            logger.info(
                "Completed request %s: %s %s - Status: %d - Time: %.4fs",
                request_id,
                request.method,
                request.url.path,
                response.status_code,
                process_time,
            )
            
            return response
            
        except Exception as exc:
            # Calculate processing time for failed requests
            process_time = time.perf_counter() - start_time
            
            # Log error
            logger.error(
                "Failed request %s: %s %s - Time: %.4fs - Error: %s",
                request_id,
                request.method,
                request.url.path,
                process_time,
                str(exc),
            )
            raise


# ------------------------------------------
# Middleware Setup Function
# ------------------------------------------

def setup_middlewares(app: FastAPI) -> None:
    """
    Configure and register all middlewares for the application.
    
    Middleware order matters! They execute in this order for requests,
    and in reverse order for responses.
    
    Args:
        app: FastAPI application instance
    """
    
    # 1. CORS Middleware (Must be first for proper preflight handling)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-Process-Time"],
    )
    logger.debug("CORS middleware configured with origins: %s", settings.cors_origins_list)
    
    # 2. GZip Compression Middleware (For responses > 1KB)
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    logger.debug("GZip compression middleware configured (min size: 1000 bytes)")
    
    # 3. Trusted Host Middleware (Prevent host header attacks)
    # In production, restrict to specific domains
    allowed_hosts = ["*"] if settings.DEBUG else ["localhost", "127.0.0.1"]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)
    logger.debug("TrustedHost middleware configured with hosts: %s", allowed_hosts)
    
    # 4. Custom Request Logging Middleware
    app.add_middleware(RequestLoggingMiddleware)
    logger.debug("Request logging middleware configured")
    
    logger.info("All middlewares configured successfully")
