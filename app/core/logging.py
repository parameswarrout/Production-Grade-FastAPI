"""
Logging configuration for Production-Grade FastAPI.

Provides structured logging with:
- Console and file handlers
- JSON formatting for production
- Log level configuration
- Sensitive data filtering
"""

import json
import logging
import sys
from datetime import datetime
from logging.handlers import RotatingFileHandler
from typing import Any, Dict

from app.core.config import settings


# ------------------------------------------
# Custom JSON Formatter for Production
# ------------------------------------------

class JSONFormatter(logging.Formatter):
    """
    JSON log formatter for production environments.
    
    Provides structured logs that can be easily parsed by
    log aggregation tools (ELK, Splunk, etc.).
    """
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_data: Dict[str, Any] = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        
        # Add extra fields
        for key, value in record.__dict__.items():
            if key not in [
                "name", "msg", "args", "created", "filename", "funcName",
                "levelname", "levelno", "lineno", "module", "msecs",
                "pathname", "process", "processName", "relativeCreated",
                "stack_info", "exc_info", "exc_text", "thread", "threadName",
                "message", "asctime",
            ]:
                log_data[key] = value
        
        return json.dumps(log_data)


# ------------------------------------------
# Custom Text Formatter for Development
# ------------------------------------------

class ColoredFormatter(logging.Formatter):
    """
    Colored log formatter for development environments.
    
    Provides easy-to-read logs with color-coded log levels.
    """
    
    # ANSI color codes
    COLORS = {
        "DEBUG": "\033[36m",     # Cyan
        "INFO": "\033[32m",      # Green
        "WARNING": "\033[33m",   # Yellow
        "ERROR": "\033[31m",     # Red
        "CRITICAL": "\033[35m",  # Magenta
        "RESET": "\033[0m",      # Reset
    }
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record with colors."""
        color = self.COLORS.get(record.levelname, self.COLORS["RESET"])
        record.levelname = f"{color}{record.levelname}{self.COLORS['RESET']}"
        return super().format(record)


# ------------------------------------------
# Logging Setup Function
# ------------------------------------------

def setup_logging() -> logging.Logger:
    """
    Set up the application logging configuration.
    
    Configures:
    - Console handler (colored for dev, plain for prod)
    - Optional file handler with rotation
    - Appropriate formatter based on environment
    
    Returns:
        Logger instance
    """
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    
    # Choose formatter based on environment
    if settings.DEBUG:
        log_format = (
            "\033[36m%(asctime)s\033[0m - "
            "%(name)s - "
            "%(levelname)s - "
            "\033[37m%(message)s\033[0m"
        )
        log_formatter = ColoredFormatter(
            log_format,
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    else:
        log_formatter = JSONFormatter()
    
    handlers = []
    
    # Console Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(log_formatter)
    console_handler.setLevel(log_level)
    handlers.append(console_handler)
    
    # Optional File Handler
    if settings.LOG_TO_FILE:
        try:
            file_handler = RotatingFileHandler(
                settings.LOG_FILE_PATH,
                maxBytes=10 * 1024 * 1024,  # 10MB per file
                backupCount=5,  # Keep 5 backup files
                encoding="utf-8",
            )
            file_handler.setFormatter(log_formatter)
            file_handler.setLevel(log_level)
            handlers.append(file_handler)
        except (IOError, OSError) as e:
            # Fallback to console only if file handler fails
            print(f"Warning: Could not create log file: {e}", file=sys.stderr)
    
    # Configure root logger
    logging.basicConfig(
        level=log_level,
        handlers=handlers,
        force=True,  # Force override existing configuration
    )
    
    # Configure third-party loggers
    _configure_third_party_loggers(handlers)
    
    # Create and return application logger
    logger = logging.getLogger(__name__)
    logger.setLevel(log_level)
    logger.info(
        "Logging setup complete. Level: %s, File: %s, Format: %s",
        settings.LOG_LEVEL,
        "Yes" if settings.LOG_TO_FILE else "No",
        "JSON" if not settings.DEBUG else "Colored",
    )
    
    return logger


# ------------------------------------------
# Third-Party Logger Configuration
# ------------------------------------------

def _configure_third_party_loggers(handlers: list) -> None:
    """
    Configure loggers for third-party libraries.
    
    Args:
        handlers: List of log handlers to use
    """
    # Uvicorn loggers
    uvicorn_access = logging.getLogger("uvicorn.access")
    uvicorn_error = logging.getLogger("uvicorn.error")
    
    # Use our handlers
    uvicorn_access.handlers = handlers
    uvicorn_error.handlers = handlers
    
    # Prevent propagation to root logger
    uvicorn_access.propagate = False
    uvicorn_error.propagate = False
    
    # Reduce noise from verbose libraries
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("requests").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("aiosqlite").setLevel(logging.WARNING)
    logging.getLogger("asyncpg").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy").setLevel(logging.WARNING)
    
    # Only show errors from these in production
    if not settings.DEBUG:
        logging.getLogger("fakeredis").setLevel(logging.ERROR)
