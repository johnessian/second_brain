"""
Base class for sandboxed Whisper engines.

Provides shared functionality for all Whisper model variants.
Each sandboxed engine loads its OWN model instance (separate from production)
and properly unloads it to free VRAM.
"""

import time
import logging
from abc import abstractmethod
from typing import Optional, Dict, Any

import torch
import whisperx

from backend.benchmarking.engines.base import TranscriptionEngine, TranscriptionResult
from backend.config import settings

logger = logging.getLogger(__name__)


class WhisperBaseEngine(TranscriptionEngine):
    """Base class for sandboxed Whisper engines.

    Each subclass specifies its model name. The base class handles:
    - Model loading with proper VRAM management
    - Transcription with alignment
    - Model unloading to free VRAM
    """

    # Subclasses must override these
    MODEL_NAME: str = ""
    COMPUTE_TYPE: str = "float16"

    def __init__(self):
        """Initialize the sandboxed Whisper engine."""
        self._model = None
        self._is_loaded = False
        self._device = "cuda" if torch.cuda.is_available() else "cpu"

    @property
    def name(self) -> str:
        """Unique identifier for this engine."""
        return f"whisper-{self.MODEL_NAME}"

    @property
    def is_loaded(self) -> bool:
        """Check if model is currently loaded."""
        return self._is_loaded and self._model is not None

    def load_model(self) -> bool:
        """Load the Whisper model into memory.

        This loads a SEPARATE instance from production, specifically
        for benchmarking. Will be unloaded after benchmark to free VRAM.

        Returns:
            True if model loaded successfully
        """
        if self._is_loaded:
            logger.info(f"{self.name}: Model already loaded")
            return True

        try:
            logger.info(f"{self.name}: Loading model on device '{self._device}'...")
            self._model = whisperx.load_model(
                self.MODEL_NAME,
                self._device,
                compute_type=self.COMPUTE_TYPE,
            )
            self._is_loaded = True
            logger.info(f"{self.name}: Model loaded successfully")
            return True

        except Exception as e:
            logger.error(f"{self.name}: Failed to load model: {e}")
            self._model = None
            self._is_loaded = False
            return False

    def unload_model(self) -> None:
        """Unload model to free VRAM.

        Unlike production wrappers, sandboxed engines MUST unload
        to free VRAM for other candidate models.
        """
        logger.info(f"{self.name}: Unloading model to free VRAM...")

        if self._model is not None:
            del self._model
            self._model = None

        self._is_loaded = False

        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        logger.info(f"{self.name}: Model unloaded, VRAM freed")

    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None
    ) -> TranscriptionResult:
        """Transcribe audio file using this Whisper model.

        Args:
            audio_path: Path to audio file
            language: Optional language code (auto-detect if None)

        Returns:
            TranscriptionResult with segments and metadata
        """
        if not self.is_loaded:
            raise RuntimeError(f"{self.name}: Model not loaded. Call load_model() first.")

        start_time = time.time()
        vram_before = self.get_vram_usage()

        try:
            # Load audio
            audio = whisperx.load_audio(audio_path)

            # Transcribe
            transcribe_options = {"batch_size": settings.WHISPER_BATCH_SIZE}
            if language:
                transcribe_options["language"] = language

            result = self._model.transcribe(audio, **transcribe_options)
            language_code = language or result.get("language", "unknown")

            segments = result.get("segments", [])

            # Align for better timestamps (optional but improves quality)
            if segments:
                try:
                    align_model, metadata = whisperx.load_align_model(
                        language_code=language_code,
                        device=self._device
                    )
                    aligned = whisperx.align(
                        segments,
                        align_model,
                        metadata,
                        audio,
                        self._device,
                        return_char_alignments=False
                    )
                    segments = aligned.get("segments", segments)

                    # Free alignment model
                    del align_model
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()

                except Exception as e:
                    logger.warning(f"{self.name}: Alignment failed, using unaligned: {e}")

            processing_time = time.time() - start_time
            vram_after = self.get_vram_usage()

            return TranscriptionResult(
                segments=segments,
                language_code=language_code,
                processing_time=processing_time,
                vram_usage=vram_after,
            )

        except Exception as e:
            logger.error(f"{self.name}: Transcription failed: {e}")
            raise

    def get_model_info(self) -> Dict[str, Any]:
        """Get information about this engine's configuration."""
        return {
            "engine": self.name,
            "model_name": self.MODEL_NAME,
            "compute_type": self.COMPUTE_TYPE,
            "device": self._device,
            "is_loaded": self._is_loaded,
            "is_sandboxed": True,
        }
