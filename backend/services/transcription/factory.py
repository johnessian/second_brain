"""
Factory for creating transcription engines based on configuration.

Provides centralized engine selection and instantiation.
"""
import logging
from backend.config import settings
from .base import TranscriptionEngineBase

logger = logging.getLogger(__name__)


def get_transcription_engine() -> TranscriptionEngineBase:
    """
    Factory function to create appropriate transcription engine.

    Selects engine based on settings.TRANSCRIPTION_ENGINE configuration.

    Returns:
        TranscriptionEngineBase: Configured transcription engine instance

    Raises:
        ValueError: If unknown engine name specified
        ImportError: If required dependencies not installed
    """
    engine_name = settings.TRANSCRIPTION_ENGINE

    logger.info(f"Loading transcription engine: {engine_name}")

    if engine_name == "whisperx":
        from .whisperx_engine import WhisperXEngine
        return WhisperXEngine()

    elif engine_name == "whisperx_3.7":
        from .whisperx_3_7_engine import WhisperX37Engine
        return WhisperX37Engine()

    elif engine_name == "voxtral":
        from .voxtral_engine import VoxtralEngine
        return VoxtralEngine()

    else:
        raise ValueError(
            f"Unknown transcription engine: {engine_name}. "
            f"Valid options: whisperx, whisperx_3.7, voxtral"
        )


# For backwards compatibility and convenience
__all__ = ["get_transcription_engine", "TranscriptionEngineBase"]
