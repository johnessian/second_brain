"""
Global error handling middleware for the FastAPI application.

Provides consistent error responses across all endpoints by catching
and formatting exceptions.
"""
from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
import logging

logger = logging.getLogger(__name__)


async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Catch all unhandled exceptions and return a consistent error response.

    This handler is the last resort for errors that weren't caught by
    more specific handlers. It logs the full traceback and returns a
    generic error message to the client.

    Args:
        request: The FastAPI request object
        exc: The exception that was raised

    Returns:
        JSONResponse with 500 status and error details

    Example Response:
        {
            "detail": "Internal server error. Please contact support if this persists.",
            "type": "internal_error"
        }
    """
    logger.error(
        f"Unhandled error on {request.method} {request.url.path}: {exc}",
        exc_info=True
    )

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "Internal server error. Please contact support if this persists.",
            "type": "internal_error"
        }
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError
) -> JSONResponse:
    """
    Handle Pydantic validation errors with detailed field-level messages.

    Triggered when request body, query parameters, or path parameters
    fail Pydantic validation. Returns detailed error information about
    which fields failed validation and why.

    Args:
        request: The FastAPI request object
        exc: The validation error from Pydantic

    Returns:
        JSONResponse with 422 status and validation details

    Example Response:
        {
            "detail": [
                {
                    "loc": ["body", "language"],
                    "msg": "field required",
                    "type": "value_error.missing"
                }
            ],
            "type": "validation_error"
        }
    """
    logger.warning(
        f"Validation error on {request.method} {request.url.path}: {exc.errors()}"
    )

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": exc.errors(),
            "type": "validation_error"
        }
    )


async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException
) -> JSONResponse:
    """
    Handle HTTP exceptions with consistent formatting.

    Catches all HTTPExceptions (including custom domain exceptions)
    and formats them consistently. Logs at INFO level since these
    are expected errors (404s, 400s, etc.).

    Args:
        request: The FastAPI request object
        exc: The HTTP exception

    Returns:
        JSONResponse with the exception's status code and details

    Example Response:
        {
            "detail": "Conversation 123 not found",
            "type": "http_error"
        }
    """
    logger.info(
        f"HTTP {exc.status_code} on {request.method} {request.url.path}: {exc.detail}"
    )

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "type": "http_error"
        }
    )
