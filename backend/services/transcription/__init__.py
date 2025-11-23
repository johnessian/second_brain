"""
Transcription engine abstraction layer.

Provides unified interface for multiple transcription engines:
- WhisperX 3.3.1 (production)
- WhisperX 3.7.4 (Option A - performance optimized)
- Voxtral (experimental - placeholder)

Usage:
    from backend.services.transcription import get_transcription_engine

    engine = get_transcription_engine()  # Auto-selects based on config
    if engine.load_models():
        result = engine.transcribe("audio.mp3", language="en")
"""
from .base import (
    TranscriptionEngineBase,
    TranscriptionResult,
    TranscriptionSegment,
    TranscriptionWord
)
from .factory import get_transcription_engine

__all__ = [
    "TranscriptionEngineBase",
    "TranscriptionResult",
    "TranscriptionSegment",
    "TranscriptionWord",
    "get_transcription_engine"
]
