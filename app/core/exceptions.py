"""
Global exception handlers for FastAPI application.

Provides consistent error response formatting and logging.
"""

import logging
import traceback
from typing import Any, Dict

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


def _format_validation_error(exc: RequestValidationError) -> list[dict[str, Any]]:
    """
    Format validation errors for JSON response.
    
    Converts Pydantic validation errors to a serializable format.
    """
    errors = []
    for error in exc.errors():
        error_dict = {
            "type": error.get("type", "validation_error"),
            "loc": error.get("loc", []),
            "msg": error.get("msg", "Validation error"),
            "input": str(error.get("input", "")) if error.get("input") is not None else None,
        }
        errors.append(error_dict)
    return errors


def add_exception_handlers(app: FastAPI) -> None:
    """Registers global exception handlers for the FastAPI app."""

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        """Handle HTTP exceptions (4xx, 5xx)."""
        logger.warning(
            "HTTP Exception at %s: Status %d - %s",
            request.url,
            exc.status_code,
            exc.detail,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": True, "message": exc.detail},
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        """Handle request validation errors (422)."""
        formatted_errors = _format_validation_error(exc)
        logger.warning("Validation Error at %s: %s", request.url, formatted_errors)
        return JSONResponse(
            status_code=422,
            content={
                "error": True,
                "message": "Validation Error",
                "details": formatted_errors,
            },
        )

    @app.exception_handler(ValidationError)
    async def pydantic_validation_exception_handler(
        request: Request,
        exc: ValidationError,
    ) -> JSONResponse:
        """Handle Pydantic validation errors."""
        logger.warning("Pydantic Validation Error at %s: %s", request.url, str(exc))
        return JSONResponse(
            status_code=422,
            content={
                "error": True,
                "message": "Data Validation Error",
                "details": str(exc),
            },
        )

    @app.exception_handler(Exception)
    async def global_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        """Handle unhandled exceptions (500)."""
        logger.error("Unhandled Exception at %s: %s", request.url, exc)
        logger.error("Traceback:\n%s", traceback.format_exc())

        return JSONResponse(
            status_code=500,
            content={"error": True, "message": "Internal Server Error"},
        )
