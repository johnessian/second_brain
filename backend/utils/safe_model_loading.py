"""
Safe Model Loading Utilities for PyTorch 2.8+ Compatibility.

PyTorch 2.6+ defaults torch.load() to weights_only=True for security, which prevents
arbitrary code execution via pickle deserialization. However, pyannote-audio 3.x
checkpoints contain configuration objects that aren't in the default safe globals list.

IMPORTANT: Due to how pyannote/whisperx load models through lightning_fabric, scoped
safe_globals cannot work - the actual torch.load() calls happen deep in the library
chain with weights_only=True explicitly passed.

The solution is to set TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1 environment variable,
which is PyTorch's official escape hatch for this situation.

Security Implications:
- This disables PyTorch's pickle security checks GLOBALLY for the process
- Only use when loading models from TRUSTED sources (HuggingFace Hub)
- The workaround is required because whisperx 3.7.4 constrains pyannote-audio<4.0.0
- When whisperx adds pyannote 4.x support, this workaround can be removed

References:
- https://docs.pytorch.org/docs/stable/notes/serialization.html
- https://github.com/m-bain/whisperX/issues/1304
- https://github.com/pyannote/pyannote-audio/issues/1908
"""

import logging
import os
from contextlib import contextmanager
from typing import List, Type, Any

logger = logging.getLogger(__name__)

# Environment variable that PyTorch checks to disable weights_only enforcement
TORCH_WEIGHTS_ONLY_ENV_VAR = "TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD"


def is_weights_only_disabled() -> bool:
    """Check if PyTorch weights_only security is currently disabled."""
    return os.environ.get(TORCH_WEIGHTS_ONLY_ENV_VAR, "").lower() in ("1", "true", "yes")


def ensure_weights_only_disabled():
    """
    Ensure the TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD environment variable is set.

    This MUST be called BEFORE importing torch or any libraries that import torch
    (like whisperx, pyannote, etc.) for the environment variable to take effect.

    If torch is already imported, this will log a warning because the setting
    may not take effect until the process is restarted.

    Returns:
        bool: True if the environment variable is now set
    """
    import sys

    if is_weights_only_disabled():
        logger.debug(f"{TORCH_WEIGHTS_ONLY_ENV_VAR} already set")
        return True

    # Check if torch is already imported
    torch_imported = "torch" in sys.modules

    # Set the environment variable
    os.environ[TORCH_WEIGHTS_ONLY_ENV_VAR] = "1"
    logger.info(f"Set {TORCH_WEIGHTS_ONLY_ENV_VAR}=1 (PyTorch pickle security disabled)")

    if torch_imported:
        logger.warning(
            f"torch was already imported before {TORCH_WEIGHTS_ONLY_ENV_VAR} was set. "
            "The setting may not take effect. For reliable operation, set this "
            "environment variable BEFORE starting the application, e.g., in the start script."
        )

    return True


def check_model_loading_ready() -> dict:
    """
    Check if the environment is properly configured for model loading.

    Returns:
        dict with:
        - ready: bool - True if model loading should work
        - weights_only_disabled: bool - True if env var is set
        - torch_imported: bool - True if torch is already loaded
        - message: str - Human-readable status message
    """
    import sys

    weights_only_disabled = is_weights_only_disabled()
    torch_imported = "torch" in sys.modules

    if weights_only_disabled:
        message = "Model loading ready: TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD is set"
        ready = True
    elif not torch_imported:
        message = (
            "Model loading may fail: TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD is not set. "
            "Call ensure_weights_only_disabled() before importing torch."
        )
        ready = False
    else:
        message = (
            "Model loading may fail: torch was imported before "
            "TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD could be set. "
            "Set this environment variable in your start script."
        )
        ready = False

    return {
        "ready": ready,
        "weights_only_disabled": weights_only_disabled,
        "torch_imported": torch_imported,
        "message": message
    }


@contextmanager
def trusted_model_loading(source: str = "unknown"):
    """
    Context manager for loading models from trusted sources with audit logging.

    This provides audit logging for model loading operations. The actual security
    handling is done via the TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD environment variable,
    which must be set before torch is imported.

    Args:
        source: Description of model source for audit logging
                (e.g., "HuggingFace:pyannote/speaker-diarization-3.1")

    Example:
        with trusted_model_loading("HuggingFace:openai/whisper-large-v3"):
            model = whisperx.load_model("large-v3", device)
    """
    logger.info(f"Loading model from trusted source: {source}")

    # Check if environment is ready
    status = check_model_loading_ready()
    if not status["ready"]:
        logger.warning(status["message"])

    try:
        yield
    finally:
        logger.info(f"Model loading complete: {source}")


# =============================================================================
# Module Initialization
# =============================================================================
#
# We attempt to set the environment variable when this module is imported.
# However, for reliable operation, the start script should set it BEFORE
# starting Python. See docs/PYTORCH_WEIGHTS_ONLY_MITIGATION_PLAN.md

def _init_module():
    """Initialize the module by ensuring the environment variable is set."""
    if not is_weights_only_disabled():
        ensure_weights_only_disabled()

# Auto-initialize when module is imported
_init_module()
