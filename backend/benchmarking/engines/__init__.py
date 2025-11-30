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

__all__ = [
    # Base classes
    "TranscriptionEngine",
    "DiarizationEngine",
    "TranscriptionResult",
    "DiarizationResult",
    # Production wrappers
    "ProductionTranscriptionEngine",
    "ProductionDiarizationEngine",
]
