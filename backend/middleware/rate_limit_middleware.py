"""
Rate Limiting Middleware for API Protection

Prevents abuse of expensive operations like summarization, embedding generation,
and search by limiting request rates per client.

OWASP LLM Security:
- Prevents DoS attacks on expensive LLM operations
- Protects against resource exhaustion
- Implements per-endpoint rate limits based on cost
"""

import time
import logging
from typing import Dict, Tuple
from collections import defaultdict, deque
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from backend.config import settings

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Token bucket rate limiting middleware.

    Implements per-client rate limiting using the token bucket algorithm.
    Different endpoints have different limits based on their computational cost.
    """

    def __init__(self, app):
        super().__init__(app)

        # Rate limit configurations: (max_requests, window_seconds)
        # Format: endpoint_pattern -> (requests, seconds)
        self.rate_limits = {
            # Summarization: Very expensive (OpenAI API calls)
            # 10 requests per 60 seconds (10 summaries/minute)
            "/conversations/*/summarize": (10, 60),
            "/conversations/*/regenerate_summary": (10, 60),
            "/conversations/*/regenerate_title": (10, 60),

            # Embedding generation: Expensive (CPU/GPU intensive)
            # 20 requests per 60 seconds
            "/conversations/*/embed": (20, 60),
            "/conversations/batch-embed": (5, 300),  # Very expensive, 5 per 5 minutes

            # Search: Moderate cost (vector similarity calculations)
            # 60 requests per 60 seconds (1/second average)
            "/search": (60, 60),

            # Transcription: Very expensive (WhisperX processing)
            # 5 uploads per 60 seconds
            "/conversations/upload_audio": (5, 60),
            "/conversations/upload_audio_url": (5, 60),
            "/conversations/upload_youtube": (5, 60),
        }

        # Storage for request history
        # Format: (client_ip, endpoint_pattern) -> deque of timestamps
        self.request_history: Dict[Tuple[str, str], deque] = defaultdict(
            lambda: deque()
        )

    def _match_endpoint(self, path: str) -> str | None:
        """
        Match request path to rate limit pattern.

        Args:
            path: Request path (e.g., "/conversations/123/summarize")

        Returns:
            Matching pattern or None (e.g., "/conversations/*/summarize")
        """
        for pattern in self.rate_limits.keys():
            # Simple wildcard matching
            pattern_parts = pattern.split("/")
            path_parts = path.split("/")

            if len(pattern_parts) != len(path_parts):
                continue

            match = True
            for pattern_part, path_part in zip(pattern_parts, path_parts):
                if pattern_part == "*":
                    continue
                if pattern_part != path_part:
                    match = False
                    break

            if match:
                return pattern

        return None

    def _get_client_id(self, request: Request) -> str:
        """
        Get client identifier for rate limiting.

        Uses X-Forwarded-For if behind proxy, otherwise client IP.

        Args:
            request: FastAPI request object

        Returns:
            Client identifier string
        """
        # Check for X-Forwarded-For header (if behind proxy)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            # X-Forwarded-For can be a comma-separated list
            return forwarded_for.split(",")[0].strip()

        # Fall back to direct client IP
        if request.client:
            return request.client.host

        # Last resort: use a default identifier
        return "unknown"

    def _is_rate_limited(self, client_id: str, endpoint_pattern: str) -> bool:
        """
        Check if client has exceeded rate limit for endpoint.

        Args:
            client_id: Client identifier
            endpoint_pattern: Matched endpoint pattern

        Returns:
            True if rate limited, False otherwise
        """
        if endpoint_pattern not in self.rate_limits:
            return False

        max_requests, window_seconds = self.rate_limits[endpoint_pattern]
        current_time = time.time()

        # Get request history for this client/endpoint
        key = (client_id, endpoint_pattern)
        history = self.request_history[key]

        # Remove timestamps outside the window
        cutoff_time = current_time - window_seconds
        while history and history[0] < cutoff_time:
            history.popleft()

        # Check if limit exceeded
        if len(history) >= max_requests:
            logger.warning(
                f"Rate limit exceeded for client {client_id} on {endpoint_pattern}: "
                f"{len(history)}/{max_requests} requests in {window_seconds}s"
            )
            return True

        # Add current request to history
        history.append(current_time)

        return False

    async def dispatch(self, request: Request, call_next) -> Response:
        """
        Process request and apply rate limiting.

        Args:
            request: FastAPI request
            call_next: Next middleware/route handler

        Returns:
            Response (possibly 429 if rate limited)
        """
        # Match request path to rate limit pattern
        endpoint_pattern = self._match_endpoint(request.url.path)

        if endpoint_pattern:
            # Get client identifier
            client_id = self._get_client_id(request)

            # Check rate limit
            if self._is_rate_limited(client_id, endpoint_pattern):
                logger.info(
                    f"Rate limit triggered: {client_id} -> {endpoint_pattern}"
                )

                # Get limit info for response
                max_requests, window_seconds = self.rate_limits[endpoint_pattern]

                raise HTTPException(
                    status_code=429,
                    detail={
                        "error": "Rate limit exceeded",
                        "message": f"Too many requests. Limit: {max_requests} requests per {window_seconds} seconds.",
                        "retry_after": window_seconds,
                    },
                )

        # Process request
        response = await call_next(request)
        return response


# Cleanup function to prevent memory leaks
def cleanup_old_entries(middleware: RateLimitMiddleware, max_age_seconds: int | None = None):
    """
    Remove old entries from rate limit history to prevent memory leaks.

    Should be called periodically (e.g., via background task).

    Args:
        middleware: RateLimitMiddleware instance
        max_age_seconds: Maximum age of entries to keep (default: from config)
    """
    if max_age_seconds is None:
        max_age_seconds = settings.RATE_LIMIT_CLEANUP_MAX_AGE

    current_time = time.time()
    cutoff_time = current_time - max_age_seconds

    # Clean up old entries
    keys_to_remove = []
    for key, history in middleware.request_history.items():
        # Remove old timestamps
        while history and history[0] < cutoff_time:
            history.popleft()

        # If history is empty, mark key for removal
        if not history:
            keys_to_remove.append(key)

    # Remove empty histories
    for key in keys_to_remove:
        del middleware.request_history[key]

    logger.debug(f"Cleaned up {len(keys_to_remove)} empty rate limit histories")
