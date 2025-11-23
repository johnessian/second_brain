"""
Application configuration from environment variables.

Uses Pydantic Settings for type-safe configuration management.
All environment variables are centralized here.
"""
from pydantic_settings import BaseSettings
from pydantic import ConfigDict
from typing import Optional
from pathlib import Path


class Settings(BaseSettings):
    """Application configuration from environment variables."""

    # Database
    DATABASE_URL: str

    # API Keys
    HF_TOKEN: str
    OPENAI_API_KEY: str

    # OpenAI Configuration
    SUMMARY_MODEL: str = "gpt-3.5-turbo"  # Default model for summaries
    TITLE_MODEL: Optional[str] = None  # Default model for titles (falls back to SUMMARY_MODEL if None)
    MAX_SUMMARY_TOKENS: int = 150

    # WhisperX Configuration
    WHISPER_MODEL_SIZE: str = "base"
    COMPUTE_TYPE: str = "int8"
    WHISPER_BATCH_SIZE: int = 16

    # Google Drive
    GOOGLE_DRIVE_CREDENTIALS_PATH: Optional[str] = "./google_credentials.json"
    GOOGLE_DRIVE_TOKEN_PATH: Optional[str] = "./google_token.json"

    # Application
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    UPLOAD_DIRECTORY: Path = Path(__file__).parent / "uploads"

    # Feature Flags
    HYBRIDRAG_ENABLED: bool = True  # Default to HybridRAG (production-tested)

    # Transcription Engine Selection (Phase 13)
    TRANSCRIPTION_ENGINE: str = "whisperx"  # Options: whisperx | whisperx_3.7 | voxtral
    OPTION_A_ENABLED: bool = False  # Enable WhisperX 3.7.4 stack
    VOXTRAL_ENABLED: bool = False  # Enable Voxtral (experimental)

    # Embedding Configuration (Phase 3)
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIMENSIONS: int = 384

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost"]

    # Security Settings (Phase 7)
    ENABLE_HSTS: bool = False  # Enable HTTP Strict Transport Security (only with HTTPS in production)

    model_config = ConfigDict(
        env_file=".env",
        case_sensitive=True,
        frozen=True  # Make settings immutable for security
    )


# Global settings instance
settings = Settings()
