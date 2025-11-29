"""
Main FastAPI application entry point.

Registers all router modules and configures the application.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
import logging
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from backend import models, database
from backend.config import settings
from backend import transcription
from backend.logging_config import setup_logging
from backend.routers import conversations, speakers, segments, tags, health, queue, search, metrics
from backend.middleware import (
    validation_exception_handler,  # Keep from old error_handler.py
    FeatureFlagMiddleware,
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
)
from backend.middleware.metrics_middleware import MetricsMiddleware
from backend.middleware.request_id_middleware import RequestIdMiddleware
from backend.middleware.exception_handlers import (
    http_exception_handler,
    unhandled_exception_handler,
)

# Setup structured logging (Phase 13 Week 3)
setup_logging(
    log_level=settings.LOG_LEVEL,
    log_file=settings.LOG_FILE,
    json_format=settings.LOG_JSON_FORMAT,
    max_bytes=settings.LOG_MAX_BYTES,
    backup_count=settings.LOG_BACKUP_COUNT
)
logger = logging.getLogger(__name__)

# Create database tables
models.Base.metadata.create_all(bind=database.engine)

# Create FastAPI app
app = FastAPI(
    title="Transcriber API",
    description="API for managing audio transcriptions, summaries, and searches.",
    version="0.1.0",
)

# Register exception handlers (must be before CORS middleware)
# Phase 12: New exception handlers with background task logging
app.add_exception_handler(Exception, unhandled_exception_handler)  # Catch all unhandled exceptions
app.add_exception_handler(RequestValidationError, validation_exception_handler)  # Validation errors
app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # HTTP exceptions (400, 404, etc.)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request ID Middleware - Generates unique ID for request tracing (Phase 13 Week 3)
# IMPORTANT: Add early so request ID is available for logging in other middlewares
app.add_middleware(RequestIdMiddleware)

# Security Headers Middleware - Adds security headers to all responses
# IMPORTANT: Add this BEFORE other middlewares so headers are added to all responses
app.add_middleware(SecurityHeadersMiddleware, enable_hsts=settings.ENABLE_HSTS)

# Rate Limiting Middleware - Prevents abuse of expensive operations
# Phase 7: LLM Security - Protects against DoS on summarization/embedding/search
app.add_middleware(RateLimitMiddleware)

# Feature Flag Middleware - Adds X-Mode header to all responses
app.add_middleware(FeatureFlagMiddleware)

# Metrics Middleware - Automatic request/response tracking (Phase 8)
# Records latency, errors, and response codes for all endpoints
app.add_middleware(MetricsMiddleware)

# Startup event - preload transcription models and start queue worker
@app.on_event("startup")
async def startup_event():
    """Preload WhisperX transcription models and start queue worker."""
    import torch

    # Log system information
    logger.info("=" * 70)
    logger.info("TRANSCRIPTION ENGINE STARTUP")
    logger.info("=" * 70)

    # Detect which engine mode is active
    engine_mode = "Production (WhisperX 3.3.1)"  # Default
    if settings.OPTION_A_ENABLED:
        engine_mode = "Option A (WhisperX 3.7.4)"
    elif settings.VOXTRAL_ENABLED:
        engine_mode = "Voxtral (Experimental)"
    elif not settings.HYBRIDRAG_ENABLED:
        engine_mode = "Legacy Mode (No HybridRAG)"

    logger.info(f"Mode: {engine_mode}")
    logger.info(f"Device: {'CUDA' if torch.cuda.is_available() else 'CPU'}")
    if torch.cuda.is_available():
        logger.info(f"CUDA Device: {torch.cuda.get_device_name(0)}")
        logger.info(f"CUDA Version: {torch.version.cuda}")
    logger.info(f"PyTorch Version: {torch.__version__}")
    logger.info(f"HybridRAG Enabled: {settings.HYBRIDRAG_ENABLED}")
    logger.info("-" * 70)

    # Load models
    logger.info("Loading transcription models...")
    if not transcription.load_models():
        logger.warning("⚠️  Transcription models failed to load at startup.")
        logger.warning("    Transcription might not work properly.")
    else:
        logger.info("✅ Transcription models loaded successfully")

    logger.info("=" * 70)

    # Start transcription queue worker
    from backend.queue_worker import transcription_worker
    import asyncio
    asyncio.create_task(transcription_worker.start())
    logger.info("Transcription queue worker started")


# Root endpoint
@app.get("/")
def read_root():
    """API root endpoint."""
    return {"message": "Welcome to the Transcriber API"}


# Include all routers
app.include_router(health.router)  # Health check endpoints (no prefix)
app.include_router(queue.router)  # Queue management and WebSocket
app.include_router(search.router)  # Semantic search (HybridRAG mode only)
app.include_router(metrics.router)  # Metrics and observability endpoints (Phase 8)
app.include_router(conversations.router)
app.include_router(speakers.router)
app.include_router(segments.router)
app.include_router(tags.router)
app.include_router(tags.conversation_tags_router)  # Tag assignment routes under /conversations


# Run with uvicorn if executed directly
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
