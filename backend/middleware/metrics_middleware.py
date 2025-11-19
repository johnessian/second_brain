"""
Metrics Middleware - Phase 8, Step 3 / Phase 12

Automatically tracks request/response metrics and latency for all API endpoints.

Features:
- Request latency tracking
- Response status code tracking
- Health check endpoint exclusion
- Sensitive data sanitization

Phase 12: Error logging moved to exception handlers (backend/middleware/exception_handlers.py).
Middleware now focuses solely on performance metrics.
"""

import time
import re
from typing import Callable
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
import logging

from backend.database import SessionLocal
from backend.services.metrics_service import MetricsService

logger = logging.getLogger(__name__)

# Patterns for endpoints to exclude from metrics
EXCLUDED_PATH_PATTERNS = [
    r"^/health.*",      # Health checks
    r"^/healthz.*",     # Health checks (k8s style)
    r"^/ready.*",       # Readiness probes
    r"^/alive.*",       # Liveness probes
    r"^/livez.*",       # Liveness probes (k8s style)
    r"^/metrics.*",     # Metrics endpoints (avoid infinite loop)
]

# Sensitive field names to redact from logs
SENSITIVE_FIELDS = [
    "password",
    "passwd",
    "secret",
    "api_key",
    "apikey",
    "token",
    "authorization",
    "auth",
    "private_key",
    "privatekey",
]


def should_exclude_path(path: str) -> bool:
    """
    Check if a path should be excluded from metrics tracking.

    Args:
        path: Request path to check

    Returns:
        True if path should be excluded, False otherwise
    """
    for pattern in EXCLUDED_PATH_PATTERNS:
        if re.match(pattern, path, re.IGNORECASE):
            return True
    return False


def sanitize_data(data: dict) -> dict:
    """
    Sanitize sensitive data from request/response data.

    Args:
        data: Dictionary that may contain sensitive fields

    Returns:
        Sanitized dictionary with sensitive fields redacted
    """
    if not isinstance(data, dict):
        return data

    sanitized = {}
    for key, value in data.items():
        # Check if field name is sensitive
        if any(sensitive in key.lower() for sensitive in SENSITIVE_FIELDS):
            sanitized[key] = "[REDACTED]"
        elif isinstance(value, dict):
            # Recursively sanitize nested dictionaries
            sanitized[key] = sanitize_data(value)
        elif isinstance(value, list):
            # Sanitize list items if they're dictionaries
            sanitized[key] = [
                sanitize_data(item) if isinstance(item, dict) else item
                for item in value
            ]
        else:
            sanitized[key] = value

    return sanitized


class MetricsMiddleware(BaseHTTPMiddleware):
    """
    Middleware for automatic metrics collection.

    Tracks request latency, errors, and response codes for all API endpoints
    (excluding health checks and metrics endpoints).
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Process request and track metrics.

        Args:
            request: Incoming HTTP request
            call_next: Next middleware/endpoint handler

        Returns:
            HTTP response
        """
        # Check if path should be excluded
        if should_exclude_path(request.url.path):
            # Skip metrics for excluded endpoints
            return await call_next(request)

        # Record start time
        start_time = time.time()

        # Process request - handle exceptions to ensure metrics are always recorded
        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception as e:
            # If call_next raises an exception, record 500 and re-raise
            logger.warning(f"Exception in call_next for {request.url.path}: {e}")
            latency_ms = (time.time() - start_time) * 1000
            try:
                self._record_metrics(
                    request=request,
                    status_code=500,
                    latency_ms=latency_ms
                )
            except Exception as metrics_error:
                logger.error(f"Failed to record metrics after exception: {metrics_error}", exc_info=True)
            raise  # Re-raise the original exception

        # Calculate latency
        latency_ms = (time.time() - start_time) * 1000

        # Record metrics (don't block response)
        try:
            self._record_metrics(
                request=request,
                status_code=status_code,
                latency_ms=latency_ms
            )
        except Exception as metrics_error:
            # Log but don't fail the request if metrics recording fails
            logger.error(f"Failed to record metrics: {metrics_error}", exc_info=True)

        return response

    def _record_metrics(
        self,
        request: Request,
        status_code: int,
        latency_ms: float
    ):
        """
        Record metrics to database.

        Uses a separate database session to avoid interfering with
        request-scoped sessions.

        Phase 12: Error logging moved to exception handlers (with background tasks).
        Middleware now only records latency metrics.

        Args:
            request: HTTP request
            status_code: Response status code
            latency_ms: Request latency in milliseconds
        """
        # Create separate DB session for metrics
        db = SessionLocal()
        try:
            metrics_service = MetricsService(db)

            # Build request metadata
            metadata = {
                "method": request.method,
                "path": request.url.path,
                "status_code": status_code,
            }

            # Add query parameters if present (sanitized)
            if request.query_params:
                metadata["query_params"] = sanitize_data(dict(request.query_params))

            # Record latency event
            metrics_service.record_event(
                event_type="latency",
                event_name="request_latency",
                value=latency_ms,
                metadata=metadata
            )

            logger.debug(
                f"Metrics recorded: {request.method} {request.url.path} "
                f"[{status_code}] {latency_ms:.2f}ms"
            )

        except Exception as e:
            logger.error(f"Error recording metrics: {e}", exc_info=True)
        finally:
            # Commit transaction to persist metrics
            try:
                db.commit()
            except Exception:
                db.rollback()
            finally:
                db.close()
