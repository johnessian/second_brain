"""
Main FastAPI application entry point.

Registers all router modules and configures the application.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from backend import models, database
from backend.config import settings
from backend import transcription
from backend.routers import conversations, speakers, segments, tags

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create database tables
models.Base.metadata.create_all(bind=database.engine)

# Create FastAPI app
app = FastAPI(
    title="Transcriber API",
    description="API for managing audio transcriptions, summaries, and searches.",
    version="0.1.0",
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup event - preload transcription models
@app.on_event("startup")
def startup_event():
    """Preload WhisperX transcription models at startup."""
    logger.info("Attempting to preload transcription models...")
    if not transcription.load_models():
        logger.warning("Transcription models failed to load at startup. Transcription might not work.")
    else:
        logger.info("Transcription models loaded successfully.")


# Root endpoint
@app.get("/")
def read_root():
    """API root endpoint."""
    return {"message": "Welcome to the Transcriber API"}


# Include all routers
app.include_router(conversations.router)
app.include_router(speakers.router)
app.include_router(segments.router)
app.include_router(tags.router)
app.include_router(tags.conversation_tags_router)  # Tag assignment routes under /conversations


# Run with uvicorn if executed directly
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
