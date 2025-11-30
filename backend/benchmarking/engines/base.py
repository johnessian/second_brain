"""
Base Engine Abstractions

Abstract base classes for transcription and diarization engines.
All engines (production + candidates) implement these interfaces.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
import torch


@dataclass
class TranscriptionResult:
    """Result from a transcription engine."""
    segments: List[Dict[str, Any]]  # [{text, start, end, ...}, ...]
    language_code: str
    processing_time: float
    vram_usage: Optional[float] = None

    @property
    def full_text(self) -> str:
        """Get concatenated text from all segments."""
        return " ".join(seg.get("text", "") for seg in self.segments)


@dataclass
class DiarizationResult:
    """Result from a diarization engine."""
    segments: List[Dict[str, Any]]  # With speaker labels
    speaker_count: int
    processing_time: float
    speakers: List[str] = field(default_factory=list)  # Unique speaker labels

    @classmethod
    def from_dataframe(cls, df, processing_time: float = 0.0) -> "DiarizationResult":
        """Create DiarizationResult from pandas DataFrame."""
        segments = df.to_dict("records")
        speakers = df["speaker"].unique().tolist() if "speaker" in df.columns else []
        return cls(
            segments=segments,
            speaker_count=len(speakers),
            processing_time=processing_time,
            speakers=speakers,
        )


class TranscriptionEngine(ABC):
    """Abstract base for all transcription engines (production + candidates).

    Each engine:
    - Has a unique name identifier
    - Can load and unload its model
    - Transcribes audio files
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier for this engine."""
        pass

    @property
    def is_loaded(self) -> bool:
        """Check if model is currently loaded."""
        return False

    @abstractmethod
    def load_model(self) -> bool:
        """Load model into memory.

        Returns:
            True if model loaded successfully
        """
        pass

    @abstractmethod
    def unload_model(self) -> None:
        """Unload model to free memory.

        Should call torch.cuda.empty_cache() if using GPU.
        """
        pass

    @abstractmethod
    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None
    ) -> TranscriptionResult:
        """Transcribe audio file.

        Args:
            audio_path: Path to audio file
            language: Optional language code (auto-detect if None)

        Returns:
            TranscriptionResult with segments and metadata
        """
        pass

    def get_vram_usage(self) -> Optional[float]:
        """Get current VRAM usage in GB.

        Returns:
            VRAM usage in GB, or None if not using GPU
        """
        if torch.cuda.is_available():
            return torch.cuda.memory_allocated() / 1024**3
        return None


class DiarizationEngine(ABC):
    """Abstract base for all diarization engines.

    Each engine:
    - Has a unique name identifier
    - Can load and unload its model
    - Assigns speakers to transcript segments
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier for this engine."""
        pass

    @property
    def is_loaded(self) -> bool:
        """Check if model is currently loaded."""
        return False

    @abstractmethod
    def load_model(self) -> bool:
        """Load model into memory.

        Returns:
            True if model loaded successfully
        """
        pass

    @abstractmethod
    def unload_model(self) -> None:
        """Unload model to free memory.

        Should call torch.cuda.empty_cache() if using GPU.
        """
        pass

    @abstractmethod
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
        pass

    def get_api_notes(self) -> List[str]:
        """Get API notes collected during operation.

        Used for documenting differences in sandbox implementations.

        Returns:
            List of API notes/observations
        """
        return []
