"""
Sandboxed Whisper distil-large-v3 Engine

Loads its OWN model instance for benchmarking (separate from production).
Properly unloads to free VRAM after benchmark.
"""

from backend.benchmarking.engines.whisper_base import WhisperBaseEngine


class WhisperDistilEngine(WhisperBaseEngine):
    """Sandboxed Whisper distil-large-v3 engine for benchmarking.

    Notes on distil-large-v3:
    - Fastest available Whisper model
    - Uses relative timestamps only (may affect alignment)
    - Good for speed-critical applications
    - Slightly lower accuracy than full models
    """

    MODEL_NAME = "distil-large-v3"
    COMPUTE_TYPE = "float16"
