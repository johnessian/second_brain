"""
Sandboxed Whisper large-v3-turbo Engine

Loads its OWN model instance for benchmarking (separate from production).
Properly unloads to free VRAM after benchmark.
"""

from backend.benchmarking.engines.whisper_base import WhisperBaseEngine


class WhisperV3TurboEngine(WhisperBaseEngine):
    """Sandboxed Whisper large-v3-turbo engine for benchmarking.

    Notes on large-v3-turbo:
    - 6x faster than large-v2
    - ~99% accuracy of full large-v3
    - RECOMMENDED for production use
    - Best speed/accuracy tradeoff
    """

    MODEL_NAME = "large-v3-turbo"
    COMPUTE_TYPE = "float16"
