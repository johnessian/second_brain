"""
Sandboxed Engine Implementations

This package contains:
- Base engine abstractions (TranscriptionEngine, DiarizationEngine)
- Production engine wrappers (wrap existing transcription.py)
- Sandboxed candidate engines for benchmarking

Each candidate engine is:
- Self-contained and minimal
- Loads its own model instance (separate from production)
- Easily removable (just delete the file)
- Easily portable to production (copy core logic)
"""

from backend.benchmarking.engines.base import (
    TranscriptionEngine,
    DiarizationEngine,
    TranscriptionResult,
    DiarizationResult,
)
from backend.benchmarking.engines.production_transcription import (
    ProductionTranscriptionEngine,
)
from backend.benchmarking.engines.production_diarization import (
    ProductionDiarizationEngine,
)

# Sandboxed transcription candidates
from backend.benchmarking.engines.whisper_base import WhisperBaseEngine
from backend.benchmarking.engines.whisper_v3_engine import WhisperV3Engine
from backend.benchmarking.engines.whisper_v3_turbo_engine import WhisperV3TurboEngine
from backend.benchmarking.engines.whisper_distil_engine import WhisperDistilEngine

# Sandboxed diarization candidates (Week 3)
from backend.benchmarking.engines.pyannote4_engine import Pyannote4Engine

__all__ = [
    # Base classes
    "TranscriptionEngine",
    "DiarizationEngine",
    "TranscriptionResult",
    "DiarizationResult",
    # Production wrappers
    "ProductionTranscriptionEngine",
    "ProductionDiarizationEngine",
    # Sandboxed transcription candidates
    "WhisperBaseEngine",
    "WhisperV3Engine",
    "WhisperV3TurboEngine",
    "WhisperDistilEngine",
    # Sandboxed diarization candidates
    "Pyannote4Engine",
]
