"""
WhisperX 3.7.4 transcription engine (Option A - Performance Optimized).

This is the Option A implementation with upgraded dependencies:
- WhisperX 3.7.4
- torch 2.8.0 + CUDA 12.8
- pyannote.audio 3.4.0 (uses TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD env var)
- numpy 2.0.2

Expected improvements:
- 6x faster transcription (large-v3-turbo model)
- Zero pyannote warnings
- Latest security patches
"""
# IMPORTANT: Import safe_model_loading BEFORE torch to ensure
# TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD is set before PyTorch initializes.
from backend.utils.safe_model_loading import trusted_model_loading

import logging
import torch
from pathlib import Path
from typing import Dict, List, Optional
from .base import (
    TranscriptionEngineBase,
    TranscriptionResult,
    TranscriptionSegment,
    TranscriptionWord
)

logger = logging.getLogger(__name__)


class WhisperX37Engine(TranscriptionEngineBase):
    """
    WhisperX 3.7.4 engine - Option A with performance improvements.

    **Status:** IMPLEMENTED in Phase 5

    **Improvements over 3.3.1:**
    - WhisperX 3.7.4 (latest stable)
    - Whisper large-v3-turbo model (6x faster!)
    - torch 2.8.0 (CUDA 12.8 support)
    - pyannote.audio 3.3.2 (eliminates warnings)
    - numpy 2.0.2 (performance improvements)

    **Dependencies:**
    See backend/requirements_option_a.txt for full dependency list.
    """

    def __init__(self):
        """Initialize WhisperX 3.7.4 engine."""
        super().__init__()
        self.engine_name = "whisperx_3.7"
        self.version = "3.7.4"
        self.model_size = "large-v3-turbo"  # 6x faster than large-v3!
        self.models_loaded = False

        # Model instances
        self._whisper_model = None
        self._diarize_model = None

        # Device configuration
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.compute_type = "int8"  # Good balance of speed/quality
        self.batch_size = 16

    def load_models(self) -> bool:
        """
        Load WhisperX 3.7.4 models with large-v3-turbo.

        Returns:
            bool: True if models loaded successfully, False otherwise
        """
        if self.models_loaded:
            logger.info("Models already loaded.")
            return True

        try:
            import whisperx
            from backend.config import settings

            logger.info(f"Loading WhisperX {self.version} with {self.model_size} on {self.device}...")

            # Load Whisper large-v3-turbo (6x faster!)
            # Use scoped safe globals for loading from trusted HuggingFace sources
            try:
                with trusted_model_loading(source=f"HuggingFace:whisperx/{self.model_size}"):
                    self._whisper_model = whisperx.load_model(
                        self.model_size,
                        self.device,
                        compute_type=self.compute_type
                    )
                logger.info(f"✓ Whisper {self.model_size} loaded successfully")
            except Exception as e:
                logger.error(f"Failed to load Whisper model: {e}", exc_info=True)
                return False

            # Load diarization model if HF token available
            if hasattr(settings, 'HF_TOKEN') and settings.HF_TOKEN:
                try:
                    logger.info("Loading diarization model (pyannote.audio 3.4.0)...")
                    with trusted_model_loading(source="HuggingFace:pyannote/speaker-diarization"):
                        self._diarize_model = whisperx.DiarizationPipeline(
                            use_auth_token=settings.HF_TOKEN,
                            device=self.device
                        )
                    logger.info("✓ Diarization model loaded successfully")
                except Exception as e:
                    logger.error(f"Failed to load diarization model: {e}", exc_info=True)
                    logger.warning("Continuing without speaker diarization")
                    self._diarize_model = None
            else:
                logger.warning("HF_TOKEN not found. Skipping diarization model loading.")
                self._diarize_model = None

            self.models_loaded = True
            logger.info("✅ WhisperX 3.7.4 models loaded successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to load models: {e}", exc_info=True)
            return False

    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None
    ) -> TranscriptionResult:
        """
        Transcribe audio using WhisperX 3.7.4 + large-v3-turbo.

        Args:
            audio_path: Path to audio file
            language: Optional language code (ISO 639-1: 'en', 'ro', 'cs', etc.)

        Returns:
            TranscriptionResult with segments, speakers, and metadata

        Raises:
            FileNotFoundError: If audio file doesn't exist
            RuntimeError: If models not loaded or transcription fails
        """
        if not Path(audio_path).is_file():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        if not self.load_models():
            raise RuntimeError("Failed to load transcription models")

        if self._whisper_model is None:
            raise RuntimeError("Whisper model not loaded")

        try:
            import whisperx

            logger.info(f"Loading audio: {audio_path}")
            audio = whisperx.load_audio(audio_path)

            # 1. Transcribe
            logger.info("Transcribing audio with large-v3-turbo...")
            transcribe_options = {"batch_size": self.batch_size}
            if language:
                logger.info(f"Forcing language: {language}")
                transcribe_options["language"] = language

            result = self._whisper_model.transcribe(audio, **transcribe_options)
            language_code = language or result.get("language", "unknown")
            logger.info(f"✓ Transcription complete. Language: {language_code}")

            # Check for segments
            if not result.get("segments"):
                logger.warning("No segments produced")
                return TranscriptionResult(
                    language=language_code,
                    segments=[],
                    speakers=[],
                    metadata={"warning": "no_segments_produced"}
                )

            # 2. Align transcript
            logger.info("Aligning transcript...")
            with trusted_model_loading(source=f"HuggingFace:alignment-model/{language_code}"):
                model_a, metadata = whisperx.load_align_model(
                    language_code=language_code,
                    device=self.device
                )
            aligned_result = whisperx.align(
                result["segments"],
                model_a,
                metadata,
                audio,
                self.device,
                return_char_alignments=False
            )
            logger.info("✓ Alignment complete")

            # Free alignment model memory
            del model_a
            if self.device == "cuda":
                torch.cuda.empty_cache()

            # 3. Diarization (if available)
            final_result = aligned_result
            if self._diarize_model:
                try:
                    logger.info("Performing speaker diarization...")
                    diarize_segments = self._diarize_model(audio)
                    final_result = whisperx.assign_word_speakers(
                        diarize_segments,
                        aligned_result
                    )
                    logger.info("✓ Diarization complete")
                except Exception as e:
                    logger.error(f"Diarization failed: {e}. Using aligned result without speakers.")
                    final_result = aligned_result
            else:
                logger.info("Diarization skipped (model not loaded)")

            # 4. Convert to TranscriptionResult
            segments = []
            speakers_set = set()

            for seg in final_result.get("segments", []):
                # Extract words if available
                words = []
                if "words" in seg and seg["words"]:
                    for w in seg["words"]:
                        words.append(TranscriptionWord(
                            word=w.get("word", ""),
                            start=w.get("start", 0.0),
                            end=w.get("end", 0.0),
                            score=w.get("score", 0.0)
                        ))

                # Extract speaker
                speaker = seg.get("speaker")
                if speaker:
                    speakers_set.add(speaker)

                segments.append(TranscriptionSegment(
                    start=seg.get("start", 0.0),
                    end=seg.get("end", 0.0),
                    text=seg.get("text", ""),
                    speaker=speaker,
                    words=words if words else None
                ))

            # Create result
            transcription_result = TranscriptionResult(
                language=language_code,
                segments=segments,
                speakers=sorted(list(speakers_set)),
                metadata={
                    "engine": self.engine_name,
                    "version": self.version,
                    "model": self.model_size,
                    "device": self.device,
                    "segments_count": len(segments),
                    "speakers_count": len(speakers_set),
                    "language_forced": language is not None
                }
            )

            logger.info(f"✅ Transcription complete: {len(segments)} segments, {len(speakers_set)} speakers")
            return transcription_result

        except Exception as e:
            logger.error(f"Transcription failed: {e}", exc_info=True)
            raise RuntimeError(f"Transcription failed: {e}")

        finally:
            # Clean up GPU memory
            if self.device == "cuda":
                torch.cuda.empty_cache()

    def get_engine_info(self) -> Dict:
        """Return WhisperX 3.7.4 engine information."""
        import torch

        return {
            "engine": "whisperx_3.7",
            "version": "3.7.4",
            "status": "active",
            "model": self.model_size,
            "device": self.device,
            "cuda_available": torch.cuda.is_available(),
            "models_loaded": self.models_loaded,
            "improvements": {
                "speed": "6x faster (large-v3-turbo vs large-v3)",
                "warnings": "zero pyannote warnings",
                "stack": "torch 2.8.0 + CUDA 12.8 + cuDNN 9.10"
            },
            "dependencies": {
                "whisperx": "3.7.4",
                "torch": torch.__version__,
                "numpy": "2.0.2",
                "pyannote.audio": "3.3.2"
            },
            "activation": "./start --new",
            "capabilities": self.get_capabilities()
        }

    def get_capabilities(self) -> Dict[str, bool]:
        """Return WhisperX 3.7.4 capabilities."""
        return {
            "word_level_timestamps": True,   # Via forced alignment
            "speaker_diarization": True,     # Via pyannote.audio 3.3.2
            "language_detection": True,      # Built-in
            "forced_alignment": True,        # Built-in
            "streaming": False               # Not supported
        }
