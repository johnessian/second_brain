"""
Application configuration from environment variables.

Uses Pydantic Settings for type-safe configuration management.
All environment variables are centralized here.

Validation ensures:
- Required fields are not empty or placeholder values
- Application fails fast at startup if misconfigured
"""
from pydantic_settings import BaseSettings
from pydantic import ConfigDict, field_validator
from typing import ClassVar, Optional, Tuple
from pathlib import Path


class Settings(BaseSettings):
    """Application configuration from environment variables."""

    # Database
    DATABASE_URL: str

    # API Keys
    HF_TOKEN: str
    OPENAI_API_KEY: str

    @field_validator('DATABASE_URL')
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        """Validate DATABASE_URL is set and not a placeholder."""
        if not v or not v.strip():
            raise ValueError(
                "DATABASE_URL must be set. "
                "Example: sqlite:////path/to/transcriber-main.db"
            )
        if v.strip().lower() in ('your_database_url_here', 'changeme', ''):
            raise ValueError(
                "DATABASE_URL contains a placeholder value. "
                "Please set a valid database URL in .env"
            )
        return v

    @field_validator('HF_TOKEN')
    @classmethod
    def validate_hf_token(cls, v: str) -> str:
        """Validate HF_TOKEN is set and not a placeholder."""
        if not v or not v.strip():
            raise ValueError(
                "HF_TOKEN must be set for speaker diarization. "
                "Get a token from https://huggingface.co/settings/tokens"
            )
        placeholders = ('your_hugging_face_token_here', 'your_hf_token', 'changeme', 'hf_xxx')
        if v.strip().lower() in placeholders:
            raise ValueError(
                "HF_TOKEN contains a placeholder value. "
                "Get a real token from https://huggingface.co/settings/tokens"
            )
        return v

    @field_validator('OPENAI_API_KEY')
    @classmethod
    def validate_openai_key(cls, v: str) -> str:
        """Validate OPENAI_API_KEY is set and not a placeholder."""
        if not v or not v.strip():
            raise ValueError(
                "OPENAI_API_KEY must be set for summarization and title generation. "
                "Get a key from https://platform.openai.com/api-keys"
            )
        placeholders = ('your_openai_api_key_here', 'your_api_key', 'changeme', 'sk-xxx')
        if v.strip().lower() in placeholders:
            raise ValueError(
                "OPENAI_API_KEY contains a placeholder value. "
                "Get a real key from https://platform.openai.com/api-keys"
            )
        return v

    # Valid transcription engine options (ClassVar - not an env var)
    VALID_TRANSCRIPTION_ENGINES: ClassVar[Tuple[str, ...]] = ('whisperx', 'whisperx_3.7', 'voxtral')

    @field_validator('TRANSCRIPTION_ENGINE')
    @classmethod
    def validate_transcription_engine(cls, v: str) -> str:
        """Validate TRANSCRIPTION_ENGINE is a valid option."""
        valid_engines = ('whisperx', 'whisperx_3.7', 'voxtral')
        if v.lower() not in valid_engines:
            raise ValueError(
                f"TRANSCRIPTION_ENGINE must be one of: {', '.join(valid_engines)}. "
                f"Got: '{v}'"
            )
        return v.lower()

    # OpenAI Configuration
    SUMMARY_MODEL: str = "gpt-3.5-turbo"  # Default model for summaries
    TITLE_MODEL: Optional[str] = None  # Default model for titles (falls back to SUMMARY_MODEL if None)
    MAX_SUMMARY_TOKENS: int = 150

    # WhisperX Configuration
    WHISPER_MODEL_SIZE: str = "base"
    COMPUTE_TYPE: str = "int8"
    WHISPER_BATCH_SIZE: int = 16

    # Model Update Configuration (Phase 13 Week 2)
    LOG_MODEL_VERSIONS_ON_STARTUP: bool = True  # Log model versions when loading models
    WHISPER_MODEL_CACHE_DIR: Optional[str] = None  # Custom cache dir (None = ~/.cache/huggingface)

    # Google Drive
    GOOGLE_DRIVE_CREDENTIALS_PATH: Optional[str] = "./google_credentials.json"
    GOOGLE_DRIVE_TOKEN_PATH: Optional[str] = "./google_token.json"

    # Application
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    UPLOAD_DIRECTORY: Path = Path(__file__).parent / "uploads"

    # Logging Configuration (Phase 13 Week 3)
    LOG_FILE: Optional[str] = None  # Path to log file (None = no file logging)
    LOG_JSON_FORMAT: bool = False  # Use JSON format for file logging
    LOG_MAX_BYTES: int = 10 * 1024 * 1024  # 10MB max log file size
    LOG_BACKUP_COUNT: int = 10  # Number of backup log files to keep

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

    # Queue Worker Configuration (Phase 13 Week 3)
    QUEUE_POLL_INTERVAL: int = 2  # Seconds between checking for new queue items
    WORKER_PAUSE_CHECK_INTERVAL: int = 1  # Seconds between pause state checks
    WORKER_CRASH_RECOVERY_DELAY: int = 5  # Seconds to wait before restarting after crash
    QUEUE_ITEM_AUTO_REMOVE_DELAY: int = 5  # Seconds before removing completed queue item

    # Rate Limiting Configuration (Phase 13 Week 3)
    RATE_LIMIT_CLEANUP_MAX_AGE: int = 3600  # Max age in seconds for rate limit history entries

    # Benchmarking Configuration (Phase 14)
    BENCHMARK_EVALUATOR_MODEL: str = "gpt-4o"  # Model for GenAI evaluation
    BENCHMARK_SAMPLE_SIZE: int = 10  # Default number of samples
    BENCHMARK_DATA_DIR: str = "benchmarking/data"  # Downloaded datasets
    BENCHMARK_STATE_DIR: str = "benchmarking/state"  # Saved benchmark state
    BENCHMARK_RESULTS_DIR: str = "benchmarking/results"  # Results JSON output
    BENCHMARK_GENAI_EVALUATIONS: int = 3  # Evaluations per comparison
    BENCHMARK_AGREEMENT_THRESHOLD: float = 0.6  # Required agreement for reliable result

    model_config = ConfigDict(
        env_file=Path(__file__).parent / ".env",
        case_sensitive=True,
        frozen=True  # Make settings immutable for security
    )


# Global settings instance
settings = Settings()
