"""
Production Diarization Engine Wrapper

Wraps the existing production diarization (from transcription.py) to match the
DiarizationEngine interface. This serves as the baseline for benchmark comparisons.

NOTE: This wrapper uses the EXISTING production diarization model that is already
loaded in transcription.py. It does NOT load new model instances.
"""

import time
import logging
from typing import Optional, List, Dict, Any

import torch
import pandas as pd

from backend.benchmarking.engines.base import DiarizationEngine, DiarizationResult
from backend.config import settings

logger = logging.getLogger(__name__)


class ProductionDiarizationEngine(DiarizationEngine):
    """Wrapper around production diarization for benchmarking.

    Uses the existing production pyannote model loaded in transcription.py.
    Serves as baseline for comparing candidate diarization models (e.g., pyannote 4.0).
    """

    def __init__(self):
        """Initialize the production diarization engine wrapper."""
        self._is_loaded = False
        self._pyannote_version = None

    @property
    def name(self) -> str:
        """Unique identifier for this engine."""
        version = self._pyannote_version or "unknown"
        return f"production-pyannote-{version}"

    @property
    def is_loaded(self) -> bool:
        """Check if model is currently loaded."""
        return self._is_loaded

    def load_model(self) -> bool:
        """Load model into memory.

        For production wrapper, this ensures the production diarization model
        is loaded but does NOT create new instances.

        Returns:
            True if model is available for use
        """
        try:
            # Import production module and check diarization availability
            from backend import transcription

            # Ensure models are loaded
            transcription.load_models()

            # Check if diarization model is available
            if transcription._diarize_model is not None:
                self._is_loaded = True

                # Get pyannote version
                try:
                    import importlib.metadata
                    self._pyannote_version = importlib.metadata.version("pyannote.audio")
                except Exception:
                    self._pyannote_version = "unknown"

                logger.info(f"Production diarization engine ready (pyannote {self._pyannote_version})")
                return True
            else:
                logger.error("Production diarization model not available (HF_TOKEN missing or load failed)")
                return False

        except Exception as e:
            logger.error(f"Error loading production diarization engine: {e}")
            return False

    def unload_model(self) -> None:
        """Unload model to free memory.

        NOTE: For production wrapper, we do NOT unload the models because
        they are shared with the running production system.
        """
        logger.info("Production diarization engine: marking as inactive (models NOT unloaded)")
        self._is_loaded = False
        # Do NOT unload production models - they are shared!

    def diarize(
        self,
        audio_path: str,
        transcript_segments: Optional[List[Dict[str, Any]]] = None
    ) -> DiarizationResult:
        """Assign speakers to transcript segments using production pyannote model.

        Args:
            audio_path: Path to audio file
            transcript_segments: Optional transcription segments to align with

        Returns:
            DiarizationResult with speaker assignments
        """
        if not self._is_loaded:
            raise RuntimeError("Engine not loaded. Call load_model() first.")

        import whisperx
        from backend import transcription

        start_time = time.time()

        # Load audio
        audio = whisperx.load_audio(audio_path)

        # Run diarization using production model
        diarize_segments = transcription._diarize_model(audio)

        processing_time = time.time() - start_time

        # If transcript segments provided, assign speakers
        if transcript_segments:
            aligned_with_speakers = whisperx.assign_word_speakers(
                diarize_segments,
                {"segments": transcript_segments}
            )
            segments_with_speakers = aligned_with_speakers.get("segments", [])
        else:
            # Convert diarization output to segment list
            # diarize_segments is a pyannote Annotation object
            segments_with_speakers = self._annotation_to_segments(diarize_segments)

        # Count unique speakers
        speakers = self._extract_unique_speakers(segments_with_speakers)

        return DiarizationResult(
            segments=segments_with_speakers,
            speaker_count=len(speakers),
            processing_time=processing_time,
            speakers=speakers
        )

    def _annotation_to_segments(self, diarization_output) -> List[Dict[str, Any]]:
        """Convert diarization output to list of segment dicts.

        Handles both:
        - pyannote.core.Annotation objects (have .itertracks() method)
        - pandas DataFrame (WhisperX format with segment, speaker columns)

        Args:
            diarization_output: Either pyannote Annotation or pandas DataFrame

        Returns:
            List of dicts with start, end, speaker keys
        """
        segments = []

        # Check if it's a pandas DataFrame (WhisperX format)
        if isinstance(diarization_output, pd.DataFrame):
            # WhisperX returns DataFrame with columns: segment, speaker
            # where segment is a pyannote.core.Segment object
            for _, row in diarization_output.iterrows():
                segment = row.get("segment")
                speaker = row.get("speaker")
                if segment is not None:
                    segments.append({
                        "start": segment.start,
                        "end": segment.end,
                        "speaker": speaker
                    })
            return segments

        # Otherwise assume it's a pyannote Annotation with itertracks()
        if hasattr(diarization_output, "itertracks"):
            for segment, _, speaker in diarization_output.itertracks(yield_label=True):
                segments.append({
                    "start": segment.start,
                    "end": segment.end,
                    "speaker": speaker
                })
            return segments

        # Fallback: log warning and return empty
        logger.warning(
            f"Unknown diarization output type: {type(diarization_output)}. "
            "Expected pyannote Annotation or pandas DataFrame."
        )
        return segments

    def _extract_unique_speakers(self, segments: List[Dict[str, Any]]) -> List[str]:
        """Extract unique speaker labels from segments.

        Args:
            segments: List of segment dicts

        Returns:
            List of unique speaker labels
        """
        speakers = set()
        for seg in segments:
            speaker = seg.get("speaker")
            if speaker:
                speakers.add(speaker)
        return sorted(list(speakers))

    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the production diarization model."""
        return {
            "engine": self.name,
            "pyannote_version": self._pyannote_version,
            "device": "cuda" if torch.cuda.is_available() else "cpu",
            "is_production": True,
            "hf_token_configured": bool(settings.HF_TOKEN),
        }

    def get_api_notes(self) -> List[str]:
        """Get API notes - production uses standard pyannote 3.x API."""
        return [
            f"Production uses pyannote.audio {self._pyannote_version}",
            "Uses DiarizationPipeline from whisperx.diarize",
            "Parameter: use_auth_token (pyannote 3.x style)",
            "Output: pyannote.core.Annotation object",
        ]
