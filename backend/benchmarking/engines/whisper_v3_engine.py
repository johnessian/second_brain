"""
Sandboxed Whisper large-v3 Engine

Loads its OWN model instance for benchmarking (separate from production).
Properly unloads to free VRAM after benchmark.
"""

from backend.benchmarking.engines.whisper_base import WhisperBaseEngine


class WhisperV3Engine(WhisperBaseEngine):
    """Sandboxed Whisper large-v3 engine for benchmarking.

    Notes on large-v3:
    - Improved accuracy over v2
    - May have hallucination issues in some cases
    - Same speed as v2
    """

    MODEL_NAME = "large-v3"
    COMPUTE_TYPE = "float16"
