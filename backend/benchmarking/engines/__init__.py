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

__all__ = [
    "TranscriptionEngine",
    "DiarizationEngine",
    "TranscriptionResult",
    "DiarizationResult",
]
