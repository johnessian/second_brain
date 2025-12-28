"""
Sandboxed Pyannote 4.0 Engine

Minimal, self-contained implementation of pyannote.audio 4.0 + community-1 model
for benchmarking against production pyannote 3.4.0.

This engine:
- Loads its OWN model instance (separate from production)
- Uses pyannote 4.0 API: 'token=' instead of 'use_auth_token='
- Uses new model: 'pyannote/speaker-diarization-community-1'
- Leverages 'exclusive_speaker_diarization' for cleaner boundaries
- Properly unloads model to free VRAM
- Documents API differences as they are discovered

API CHANGES FROM 3.4.0 TO 4.0:
1. Parameter: use_auth_token -> token
2. Model: pyannote/speaker-diarization-3.1 -> pyannote/speaker-diarization-community-1
3. New feature: output.exclusive_speaker_diarization (no overlapping segments)
4. Cache: Uses huggingface_hub cache only (~/.cache/huggingface/hub/)
5. Audio: Must ensure mono audio (multi-channel not auto-downmixed)
"""

import time
import logging
from typing import Optional, List, Dict, Any

import torch
import pandas as pd

from backend.benchmarking.engines.base import DiarizationEngine, DiarizationResult
from backend.config import settings

logger = logging.getLogger(__name__)


class Pyannote4Engine(DiarizationEngine):
    """Sandboxed implementation of pyannote 4.0 + community-1 model.

    Key differences from production (pyannote 3.4.0):
    - Uses 'token=' parameter instead of 'use_auth_token='
    - Uses community-1 model (released Nov 19, 2025)
    - Uses exclusive_speaker_diarization for cleaner boundaries
    - Loads its own model instance (not shared with production)
    """

    MODEL_NAME = "pyannote/speaker-diarization-community-1"
    FALLBACK_MODEL = "pyannote/speaker-diarization-3.1"

    def __init__(self, use_exclusive_diarization: bool = True):
        """Initialize the Pyannote 4.0 engine.

        Args:
            use_exclusive_diarization: If True, use exclusive_speaker_diarization
                                      for non-overlapping segments (cleaner boundaries)
        """
        self._pipeline = None
        self._is_loaded = False
        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        self._use_exclusive = use_exclusive_diarization
        self._api_notes: List[str] = []
        self._pyannote_version: Optional[str] = None
        self._model_used: Optional[str] = None

    @property
    def name(self) -> str:
        """Unique identifier for this engine."""
        version = self._pyannote_version or "4.0"
        model_suffix = "community-1" if "community" in (self._model_used or "") else "3.1"
        return f"pyannote-{version}-{model_suffix}"

    @property
    def is_loaded(self) -> bool:
        """Check if model is currently loaded."""
        return self._is_loaded and self._pipeline is not None

    def load_model(self) -> bool:
        """Load pyannote 4.0 model into memory.

        Returns:
            True if model loaded successfully
        """
        if self._is_loaded:
            logger.info("Pyannote 4.0 engine already loaded")
            return True

        if not settings.HF_TOKEN:
            logger.error("HF_TOKEN not configured. Required for pyannote models.")
            self._api_notes.append("ERROR: HF_TOKEN required for pyannote models")
            return False

        try:
            # Get pyannote version for API notes
            try:
                import importlib.metadata
                self._pyannote_version = importlib.metadata.version("pyannote.audio")
                self._api_notes.append(f"pyannote.audio version: {self._pyannote_version}")
            except Exception:
                self._pyannote_version = "unknown"

            # Import pyannote.audio Pipeline directly (not through WhisperX)
            from pyannote.audio import Pipeline

            self._api_notes.append(f"Importing Pipeline from pyannote.audio directly")

            # Try community-1 model first (pyannote 4.0 default)
            try:
                logger.info(f"Loading {self.MODEL_NAME}...")
                self._pipeline = Pipeline.from_pretrained(
                    self.MODEL_NAME,
                    token=settings.HF_TOKEN  # 4.0 API: 'token=' not 'use_auth_token='
                )
                self._model_used = self.MODEL_NAME
                self._api_notes.append(f"Loaded model: {self.MODEL_NAME}")
                self._api_notes.append("Used 'token=' parameter (pyannote 4.0 API)")

            except Exception as e:
                # Fallback to 3.1 model if community-1 not available
                logger.warning(f"Failed to load {self.MODEL_NAME}: {e}")
                logger.info(f"Falling back to {self.FALLBACK_MODEL}...")

                self._pipeline = Pipeline.from_pretrained(
                    self.FALLBACK_MODEL,
                    token=settings.HF_TOKEN
                )
                self._model_used = self.FALLBACK_MODEL
                self._api_notes.append(f"Fallback model: {self.FALLBACK_MODEL}")
                self._api_notes.append(f"community-1 unavailable: {str(e)[:100]}")

            # Move to GPU if available
            if self._device == "cuda":
                self._pipeline = self._pipeline.to(torch.device("cuda"))
                self._api_notes.append(f"Moved pipeline to CUDA")

            self._is_loaded = True
            logger.info(f"Pyannote 4.0 engine loaded successfully on {self._device}")
            return True

        except Exception as e:
            logger.error(f"Failed to load Pyannote 4.0 engine: {e}")
            self._api_notes.append(f"ERROR loading: {str(e)}")
            return False

    def unload_model(self) -> None:
        """Unload model to free VRAM.

        Unlike production wrapper, this engine MUST unload to free GPU memory.
        """
        logger.info("Unloading Pyannote 4.0 engine...")

        if self._pipeline is not None:
            # Delete the pipeline
            del self._pipeline
            self._pipeline = None

        self._is_loaded = False

        # Clear CUDA cache
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            logger.info("CUDA cache cleared")

        self._api_notes.append("Model unloaded, VRAM freed")

    def diarize(
        self,
        audio_path: str,
        transcript_segments: Optional[List[Dict[str, Any]]] = None
    ) -> DiarizationResult:
        """Assign speakers to transcript segments.

        Args:
            audio_path: Path to audio file
            transcript_segments: Optional transcription segments to align with

        Returns:
            DiarizationResult with speaker assignments
        """
        if not self.is_loaded:
            raise RuntimeError("Engine not loaded. Call load_model() first.")

        start_time = time.time()

        try:
            # Load and preprocess audio to ensure 16kHz mono
            # Pyannote 4.0 is strict about sample rate - must be exactly 16kHz
            logger.info(f"Running diarization on {audio_path}")
            audio_input = self._load_audio(audio_path)

            # Run diarization pipeline with preprocessed audio
            output = self._pipeline(audio_input)

            # Get diarization output
            # In pyannote 4.0, output has both regular and exclusive diarization
            if self._use_exclusive and hasattr(output, 'exclusive_speaker_diarization'):
                # Use exclusive mode for cleaner, non-overlapping segments
                diarization = output.exclusive_speaker_diarization
                self._api_notes.append("Used exclusive_speaker_diarization (no overlaps)")
            elif hasattr(output, 'speaker_diarization'):
                # Fallback to regular speaker_diarization
                diarization = output.speaker_diarization
                self._api_notes.append("Used speaker_diarization (may have overlaps)")
            else:
                # Direct output (older pyannote versions)
                diarization = output
                self._api_notes.append("Output is direct Annotation object")

            processing_time = time.time() - start_time

            # Convert to DataFrame for WhisperX compatibility
            diarize_df = self._to_dataframe(diarization)

            # If transcript segments provided, assign speakers using WhisperX
            if transcript_segments:
                import whisperx
                aligned_with_speakers = whisperx.assign_word_speakers(
                    diarize_df,
                    {"segments": transcript_segments}
                )
                segments_with_speakers = aligned_with_speakers.get("segments", [])
                self._api_notes.append("Assigned speakers to transcript segments via whisperx")
            else:
                # Return just the diarization segments
                segments_with_speakers = diarize_df.to_dict("records")

            # Extract unique speakers
            speakers = self._extract_unique_speakers(segments_with_speakers)

            logger.info(
                f"Diarization complete: {len(speakers)} speakers, "
                f"{len(segments_with_speakers)} segments, "
                f"{processing_time:.2f}s"
            )

            return DiarizationResult(
                segments=segments_with_speakers,
                speaker_count=len(speakers),
                processing_time=processing_time,
                speakers=speakers
            )

        except Exception as e:
            logger.error(f"Diarization failed: {e}")
            self._api_notes.append(f"Diarization error: {str(e)}")
            raise

    def _load_audio(self, audio_path: str) -> Dict[str, Any]:
        """Load audio file and resample to 16kHz mono for pyannote.

        Pyannote 4.0 is strict about audio format:
        - Must be mono channel
        - Must be exactly 16kHz sample rate

        Args:
            audio_path: Path to audio file

        Returns:
            Dict with 'waveform' (torch.Tensor) and 'sample_rate' (int)
            compatible with pyannote Pipeline input
        """
        import torchaudio

        # Load audio
        waveform, sample_rate = torchaudio.load(audio_path)

        # Convert to mono if stereo
        if waveform.shape[0] > 1:
            waveform = torch.mean(waveform, dim=0, keepdim=True)
            self._api_notes.append(f"Converted {waveform.shape[0]}-channel to mono")

        # Resample to 16kHz if needed
        target_sr = 16000
        if sample_rate != target_sr:
            resampler = torchaudio.transforms.Resample(
                orig_freq=sample_rate,
                new_freq=target_sr
            )
            waveform = resampler(waveform)
            self._api_notes.append(f"Resampled from {sample_rate}Hz to {target_sr}Hz")

        # Return in format expected by pyannote Pipeline
        return {"waveform": waveform, "sample_rate": target_sr}

    def _to_dataframe(self, diarization) -> pd.DataFrame:
        """Convert pyannote Annotation to WhisperX-compatible DataFrame.

        Args:
            diarization: pyannote.core.Annotation object

        Returns:
            DataFrame with columns: start, end, speaker
        """
        records = []
        for segment, track, speaker in diarization.itertracks(yield_label=True):
            records.append({
                "start": segment.start,
                "end": segment.end,
                "speaker": speaker
            })
        return pd.DataFrame(records)

    def _extract_unique_speakers(self, segments: List[Dict[str, Any]]) -> List[str]:
        """Extract unique speaker labels from segments.

        Args:
            segments: List of segment dicts

        Returns:
            Sorted list of unique speaker labels
        """
        speakers = set()
        for seg in segments:
            speaker = seg.get("speaker")
            if speaker:
                speakers.add(speaker)
        return sorted(list(speakers))

    def get_api_notes(self) -> List[str]:
        """Get API notes collected during operation.

        Returns:
            List of API notes/observations for migration documentation
        """
        return self._api_notes.copy()

    def get_model_info(self) -> Dict[str, Any]:
        """Get information about this diarization engine."""
        return {
            "engine": self.name,
            "pyannote_version": self._pyannote_version,
            "model": self._model_used,
            "device": self._device,
            "use_exclusive_diarization": self._use_exclusive,
            "is_loaded": self.is_loaded,
            "is_sandboxed": True,
            "api_notes": self.get_api_notes(),
        }
