"""
WhisperX 3.3.1 transcription engine (Current Production).

This is a wrapper around the existing backend/transcription.py implementation,
adapted to use the new TranscriptionEngineBase interface.
"""
import logging
from typing import Dict, Optional
from .base import (
    TranscriptionEngineBase,
    TranscriptionResult,
    TranscriptionSegment,
    TranscriptionWord
)

logger = logging.getLogger(__name__)


class WhisperXEngine(TranscriptionEngineBase):
    """
    WhisperX 3.3.1 engine - Current production implementation.

    Wraps the existing backend/transcription.py functionality to provide
    compatibility with the new transcription engine interface.

    **Full implementation:** Phase 5 (will refactor existing code to use this interface)
    """

    def __init__(self):
        """Initialize WhisperX 3.3.1 engine."""
        super().__init__()
        self.engine_name = "whisperx"
        self.version = "3.3.1"
        self.models_loaded = False

    def load_models(self) -> bool:
        """
        Load WhisperX models.

        **TODO Phase 5:** Refactor backend/transcription.py load_models() to use this.

        Raises:
            NotImplementedError: Temporarily - will be implemented in Phase 5
        """
        raise NotImplementedError(
            "WhisperX 3.3.1 engine wrapper not yet implemented.\n"
            "This will be completed in Phase 5 by refactoring the existing\n"
            "backend/transcription.py code to use the new interface.\n\n"
            "For now, the application continues using backend/transcription.py directly."
        )

    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None
    ) -> TranscriptionResult:
        """
        Transcribe audio using WhisperX 3.3.1.

        **TODO Phase 5:** Refactor backend/transcription.py to return TranscriptionResult.

        Raises:
            NotImplementedError: Temporarily - will be implemented in Phase 5
        """
        raise NotImplementedError(
            "WhisperX 3.3.1 transcription wrapper not yet implemented.\n"
            "Phase 5 will refactor existing code to use this interface."
        )

    def get_engine_info(self) -> Dict:
        """Return WhisperX 3.3.1 engine information."""
        return {
            "engine": "whisperx",
            "version": "3.3.1",
            "status": "production",
            "implementation": "legacy_transcription_py",
            "note": "Using existing backend/transcription.py until Phase 5 refactor",
            "capabilities": self.get_capabilities()
        }

    def get_capabilities(self) -> Dict[str, bool]:
        """Return WhisperX 3.3.1 capabilities."""
        return {
            "word_level_timestamps": True,   # Via forced alignment
            "speaker_diarization": True,     # Via pyannote.audio
            "language_detection": True,      # Built-in
            "forced_alignment": True,        # Built-in
            "streaming": False               # Not supported
        }
