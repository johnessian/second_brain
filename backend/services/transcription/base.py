"""
Base abstraction for transcription engines.

Defines unified interfaces for all transcription engines (WhisperX, Voxtral, etc.)
to ensure consistent behavior and easy switching between implementations.
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Optional
from dataclasses import dataclass, field


@dataclass
class TranscriptionWord:
    """Word-level timestamp information."""
    word: str
    start: float
    end: float
    score: float = 0.0


@dataclass
class TranscriptionSegment:
    """Unified segment format across all engines."""
    start: float
    end: float
    text: str
    speaker: Optional[str] = None
    words: Optional[List[TranscriptionWord]] = field(default_factory=list)

    def to_dict(self) -> Dict:
        """Convert to dictionary format."""
        return {
            "start": self.start,
            "end": self.end,
            "text": self.text,
            "speaker": self.speaker,
            "words": [
                {"word": w.word, "start": w.start, "end": w.end, "score": w.score}
                for w in (self.words or [])
            ] if self.words else None
        }


@dataclass
class TranscriptionResult:
    """Unified result format across all engines."""
    language: str
    segments: List[TranscriptionSegment]
    speakers: List[str]
    metadata: Dict

    def to_dict(self) -> Dict:
        """Convert to dictionary format."""
        return {
            "language": self.language,
            "segments": [seg.to_dict() for seg in self.segments],
            "speakers": self.speakers,
            "metadata": self.metadata
        }


class TranscriptionEngineBase(ABC):
    """
    Abstract base class for all transcription engines.

    Provides a unified interface for transcription operations,
    allowing the application to switch between different engines
    (WhisperX, Voxtral, etc.) without changing business logic.
    """

    def __init__(self):
        """Initialize the transcription engine."""
        self.engine_name: str = "base"
        self.version: str = "unknown"
        self.models_loaded: bool = False

    @abstractmethod
    def load_models(self) -> bool:
        """
        Preload models on startup.

        Returns:
            bool: True if models loaded successfully, False otherwise
        """
        pass

    @abstractmethod
    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None
    ) -> TranscriptionResult:
        """
        Transcribe audio file.

        Args:
            audio_path: Path to audio file
            language: Optional language code ('en', 'ro', 'cs', etc.)
                     If None, auto-detect language

        Returns:
            TranscriptionResult with segments, speakers, and metadata
        """
        pass

    @abstractmethod
    def get_engine_info(self) -> Dict:
        """
        Return engine metadata.

        Returns:
            Dictionary with engine information (name, version, capabilities, etc.)
        """
        pass

    def is_loaded(self) -> bool:
        """Check if models are loaded."""
        return self.models_loaded

    def get_capabilities(self) -> Dict[str, bool]:
        """
        Return engine capabilities.

        Default implementation - engines should override with specific capabilities.

        Returns:
            Dictionary of capability flags
        """
        return {
            "word_level_timestamps": False,
            "speaker_diarization": False,
            "language_detection": False,
            "forced_alignment": False,
            "streaming": False
        }
