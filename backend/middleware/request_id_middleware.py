"""
Request ID Middleware

Generates unique request IDs for request tracing and correlation.
The request ID is:
- Added to all log entries via contextvars
- Returned in the X-Request-ID response header
- Usable for correlating logs across services

Phase 13 Week 3 Task 3.5
"""

import uuid
import logging
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from backend.logging_config import request_id_var

logger = logging.getLogger(__name__)


class RequestIdMiddleware(BaseHTTPMiddleware):
    """
    Middleware that adds a unique request ID to each request.

    The request ID is:
    - Generated as a UUID v4
    - Stored in a context variable for logging
    - Added to the response as X-Request-ID header
    - Can be provided by client via X-Request-ID header (for distributed tracing)

    Usage:
        Add to FastAPI app:
            app.add_middleware(RequestIdMiddleware)

        In logs, request ID appears automatically:
            [a1b2c3d4] 2025-01-01 12:00:00 - INFO - Processing request

        Client can retrieve via response header:
            X-Request-ID: a1b2c3d4-e5f6-7890-abcd-ef1234567890
    """

    REQUEST_ID_HEADER = "X-Request-ID"

    async def dispatch(self, request: Request, call_next) -> Response:
        """
        Process request with unique request ID.

        Args:
            request: FastAPI request object
            call_next: Next middleware/route handler

        Returns:
            Response with X-Request-ID header
        """
        # Check if client provided a request ID (for distributed tracing)
        request_id = request.headers.get(self.REQUEST_ID_HEADER)

        if not request_id:
            # Generate new request ID
            request_id = str(uuid.uuid4())

        # Set request ID in context variable (for logging)
        token = request_id_var.set(request_id)

        try:
            # Log request start
            logger.debug(
                f"Request started: {request.method} {request.url.path}"
            )

            # Process request
            response = await call_next(request)

            # Add request ID to response headers
            response.headers[self.REQUEST_ID_HEADER] = request_id

            # Log request completion
            logger.debug(
                f"Request completed: {request.method} {request.url.path} "
                f"-> {response.status_code}"
            )

            return response

        finally:
            # Reset context variable
            request_id_var.reset(token)


def get_current_request_id() -> str | None:
    """
    Get the current request ID from context.

    Returns:
        Current request ID or None if not in request context

    Example:
        from backend.middleware.request_id_middleware import get_current_request_id

        request_id = get_current_request_id()
        if request_id:
            # Include in external API calls, database records, etc.
            headers = {"X-Request-ID": request_id}
    """
    return request_id_var.get()
