"""
Production Transcription Engine Wrapper

Wraps the existing production transcription.py to match the TranscriptionEngine
interface. This serves as the baseline for benchmark comparisons.

NOTE: This wrapper uses the EXISTING production models that are already loaded.
It does NOT load new model instances - it reuses the global singletons from
transcription.py. This is intentional:
- Production system continues running normally during benchmarks
- No additional VRAM usage for the baseline
- Represents actual production performance
"""

import time
import logging
from typing import Optional, Dict, Any

import torch

from backend.benchmarking.engines.base import TranscriptionEngine, TranscriptionResult
from backend.config import settings

logger = logging.getLogger(__name__)


class ProductionTranscriptionEngine(TranscriptionEngine):
    """Wrapper around production transcription.py for benchmarking.

    Uses the existing production models - does NOT load new instances.
    Serves as baseline for comparing candidate models.
    """

    def __init__(self):
        """Initialize the production transcription engine wrapper."""
        self._is_loaded = False
        self._model_name = settings.WHISPER_MODEL_SIZE

    @property
    def name(self) -> str:
        """Unique identifier for this engine."""
        return f"production-whisper-{self._model_name}"

    @property
    def is_loaded(self) -> bool:
        """Check if model is currently loaded."""
        return self._is_loaded

    def load_model(self) -> bool:
        """Load model into memory.

        For production wrapper, this ensures the production models are loaded
        but does NOT create new instances.

        Returns:
            True if model is available for use
        """
        try:
            # Import production module and use its load function
            from backend import transcription

            # Use the production load_models function
            if transcription.load_models():
                self._is_loaded = True
                logger.info(f"Production transcription engine ready (model: {self._model_name})")
                return True
            else:
                logger.error("Failed to load production transcription models")
                return False

        except Exception as e:
            logger.error(f"Error loading production transcription engine: {e}")
            return False

    def unload_model(self) -> None:
        """Unload model to free memory.

        NOTE: For production wrapper, we do NOT unload the models because
        they are shared with the running production system. We only mark
        this wrapper as no longer active.
        """
        logger.info("Production transcription engine: marking as inactive (models NOT unloaded)")
        self._is_loaded = False
        # Do NOT unload production models - they are shared!

    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None
    ) -> TranscriptionResult:
        """Transcribe audio file using production Whisper model.

        Args:
            audio_path: Path to audio file
            language: Optional language code (auto-detect if None)

        Returns:
            TranscriptionResult with segments and metadata
        """
        if not self._is_loaded:
            raise RuntimeError("Engine not loaded. Call load_model() first.")

        from backend import transcription

        start_time = time.time()
        vram_before = self.get_vram_usage()

        # Call production transcription function
        result = transcription.transcribe_audio(audio_path, language=language)

        processing_time = time.time() - start_time
        vram_after = self.get_vram_usage()

        if result is None:
            raise RuntimeError(f"Production transcription failed for {audio_path}")

        # Convert to TranscriptionResult
        return TranscriptionResult(
            segments=result.get("segments", []),
            language_code=result.get("language_code", language or "unknown"),
            processing_time=processing_time,
            vram_usage=vram_after if vram_after else None
        )

    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the production model configuration."""
        return {
            "engine": self.name,
            "model_size": self._model_name,
            "compute_type": settings.COMPUTE_TYPE,
            "batch_size": settings.WHISPER_BATCH_SIZE,
            "device": "cuda" if torch.cuda.is_available() else "cpu",
            "is_production": True,
        }
