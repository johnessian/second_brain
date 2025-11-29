"""
Structured Logging Configuration

Provides production-ready logging with:
- JSON structured logging (for log aggregation)
- Log rotation (10MB, keep 10 files)
- Separate file/console handlers
- Configurable log levels per module
- Request ID context injection

Phase 13 Week 3 Task 3.4
"""

import logging
import logging.handlers
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from contextvars import ContextVar

# Context variable for request ID (set by middleware)
request_id_var: ContextVar[Optional[str]] = ContextVar('request_id', default=None)


class JSONFormatter(logging.Formatter):
    """
    JSON formatter for structured logging.

    Outputs log records as JSON objects for easy parsing by log aggregators
    like ELK Stack, Splunk, or CloudWatch.
    """

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Add request ID if available
        request_id = request_id_var.get()
        if request_id:
            log_data["request_id"] = request_id

        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        # Add extra fields
        if hasattr(record, 'extra_fields'):
            log_data.update(record.extra_fields)

        return json.dumps(log_data)


class StandardFormatter(logging.Formatter):
    """
    Human-readable formatter for console output.

    Includes request ID when available for correlation.
    """

    def format(self, record: logging.LogRecord) -> str:
        """Format log record with optional request ID."""
        request_id = request_id_var.get()
        if request_id:
            # Truncate request ID for readability
            short_id = request_id[:8]
            return f"[{short_id}] {super().format(record)}"
        return super().format(record)


def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    json_format: bool = False,
    max_bytes: int = 10 * 1024 * 1024,  # 10MB
    backup_count: int = 10
) -> None:
    """
    Configure application logging with console and optional file handlers.

    Args:
        log_level: Default log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Optional path to log file. If None, file logging is disabled.
        json_format: Use JSON format for file logging (recommended for production)
        max_bytes: Maximum log file size before rotation (default: 10MB)
        backup_count: Number of backup files to keep (default: 10)

    Example:
        # Development setup
        setup_logging(log_level="DEBUG")

        # Production setup with JSON file logging
        setup_logging(
            log_level="INFO",
            log_file="logs/app.log",
            json_format=True
        )
    """
    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))

    # Remove existing handlers
    root_logger.handlers = []

    # Console handler (always present)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, log_level.upper()))
    console_formatter = StandardFormatter(
        fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)

    # File handler (if log file specified)
    if log_file:
        # Ensure log directory exists
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        # Rotating file handler
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(getattr(logging, log_level.upper()))

        # Use JSON or standard format
        if json_format:
            file_handler.setFormatter(JSONFormatter())
        else:
            file_handler.setFormatter(StandardFormatter(
                fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S"
            ))

        root_logger.addHandler(file_handler)

    # Configure specific loggers
    configure_module_loggers(log_level)


def configure_module_loggers(default_level: str) -> None:
    """
    Configure log levels for specific modules.

    Reduces noise from third-party libraries while keeping
    application logs at the desired level.

    Args:
        default_level: Default log level for application loggers
    """
    # Reduce noise from external libraries
    noisy_loggers = [
        "urllib3",
        "httpx",
        "httpcore",
        "openai",
        "asyncio",
        "watchfiles",
        "uvicorn.access",
        "uvicorn.error",
        "sqlalchemy.engine",
        "sentence_transformers",
    ]

    for logger_name in noisy_loggers:
        logging.getLogger(logger_name).setLevel(logging.WARNING)

    # Application loggers at default level
    app_loggers = [
        "backend",
        "backend.services",
        "backend.routers",
        "backend.middleware",
    ]

    for logger_name in app_loggers:
        logging.getLogger(logger_name).setLevel(getattr(logging, default_level.upper()))


def get_request_logger(name: str) -> logging.Logger:
    """
    Get a logger that automatically includes request context.

    Use this for request-scoped logging where request ID correlation
    is important.

    Args:
        name: Logger name (typically __name__)

    Returns:
        Logger instance with request context

    Example:
        logger = get_request_logger(__name__)
        logger.info("Processing request")  # Includes request ID automatically
    """
    return logging.getLogger(name)


class LoggingContextAdapter(logging.LoggerAdapter):
    """
    Logger adapter that adds extra context fields to log records.

    Useful for adding structured data to logs without modifying
    each log call.

    Example:
        logger = LoggingContextAdapter(
            logging.getLogger(__name__),
            {"user_id": 123, "action": "upload"}
        )
        logger.info("File uploaded")  # Includes user_id and action
    """

    def process(self, msg, kwargs):
        """Add extra fields to log record."""
        # Store extra fields on the record
        if 'extra' not in kwargs:
            kwargs['extra'] = {}
        kwargs['extra']['extra_fields'] = self.extra
        return msg, kwargs
