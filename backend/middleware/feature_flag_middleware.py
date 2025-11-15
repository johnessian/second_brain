"""
Feature flag middleware for dual-mode operation.

Adds X-Mode header to all responses indicating whether the application
is running in legacy or HybridRAG mode.
"""
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from backend.config import settings


class FeatureFlagMiddleware(BaseHTTPMiddleware):
    """
    Middleware that adds mode header to all responses.

    Adds X-Mode header to indicate operational mode:
    - "legacy": Traditional SQLite-only mode (default)
    - "hybridrag": HybridRAG semantic search mode

    The mode is determined by settings.HYBRIDRAG_ENABLED, which can
    ONLY be set via environment variable at startup for security.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        """
        Process request and add mode header to response.

        Args:
            request: The incoming request
            call_next: The next middleware or endpoint handler

        Returns:
            Response with X-Mode header added
        """
        # Process request through the application
        response = await call_next(request)

        # Add mode header based on feature flag
        mode = "hybridrag" if settings.HYBRIDRAG_ENABLED else "legacy"
        response.headers["X-Mode"] = mode

        return response
