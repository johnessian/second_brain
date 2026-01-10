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

EXIT CRITERIA (when this workaround can be removed):
- pyannote-audio >= 4.0.0 has native PyTorch 2.6+ weights_only support
- whisperx must update its constraint from pyannote-audio<4.0.0 to allow 4.x
- Monitor: https://github.com/m-bain/whisperX/issues/1304
- Monitor: whisperx releases on PyPI for updated pyannote constraint

References:
- https://docs.pytorch.org/docs/stable/notes/serialization.html
- https://github.com/m-bain/whisperX/issues/1304
- https://github.com/pyannote/pyannote-audio/issues/1908
"""

import logging
import os
import warnings
from contextlib import contextmanager
from typing import Dict, Tuple, Optional

logger = logging.getLogger(__name__)

# =============================================================================
# Version Detection and Deprecation Checking
# =============================================================================

# Minimum pyannote-audio version that has native PyTorch 2.6+ support
PYANNOTE_MIN_VERSION_NO_WORKAROUND = (4, 0, 0)


def _get_package_version(package_name: str) -> Optional[str]:
    """Get installed version of a Python package."""
    try:
        import importlib.metadata
        return importlib.metadata.version(package_name)
    except Exception:
        return None


def _parse_version(version_str: str) -> Tuple[int, ...]:
    """Parse version string into tuple of integers for comparison."""
    try:
        # Handle versions like "3.4.0", "4.0.0rc1", "4.0.0.dev1"
        # Strip any non-numeric suffix after the version numbers
        import re
        match = re.match(r'^(\d+)\.(\d+)\.(\d+)', version_str)
        if match:
            return tuple(int(x) for x in match.groups())
        return (0, 0, 0)
    except Exception:
        return (0, 0, 0)


def check_workaround_still_needed() -> Dict:
    """
    Check if the TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD workaround is still needed.

    Returns:
        dict with:
        - needed: bool - True if workaround is still required
        - pyannote_version: str - Installed pyannote-audio version
        - whisperx_version: str - Installed whisperx version
        - reason: str - Explanation of why workaround is/isn't needed
        - action: str - Recommended action if workaround not needed
    """
    pyannote_version = _get_package_version("pyannote.audio") or "unknown"
    whisperx_version = _get_package_version("whisperx") or "unknown"

    result = {
        "pyannote_version": pyannote_version,
        "whisperx_version": whisperx_version,
        "needed": True,
        "reason": "",
        "action": ""
    }

    # Check pyannote-audio version
    if pyannote_version != "unknown":
        parsed = _parse_version(pyannote_version)
        if parsed >= PYANNOTE_MIN_VERSION_NO_WORKAROUND:
            result["needed"] = False
            result["reason"] = (
                f"pyannote-audio {pyannote_version} >= 4.0.0 has native PyTorch 2.6+ support. "
                "The TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD workaround is no longer needed."
            )
            result["action"] = (
                "Remove the workaround:\n"
                "1. Delete TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD from environment/start scripts\n"
                "2. Remove safe_model_loading imports from transcription modules\n"
                "3. Update docs/PYTORCH_WEIGHTS_ONLY_MITIGATION_PLAN.md to mark as resolved\n"
                "4. Consider removing this module entirely"
            )
            return result

    # If we get here, workaround is still needed
    result["reason"] = (
        f"pyannote-audio {pyannote_version} < 4.0.0 requires the workaround. "
        f"whisperx {whisperx_version} constrains pyannote-audio<4.0.0. "
        "Monitor https://github.com/m-bain/whisperX/issues/1304 for updates."
    )
    result["action"] = "Keep workaround active. Check for whisperx updates periodically."

    return result


def _check_and_warn_if_deprecated():
    """
    Check if workaround is deprecated and emit a warning if so.

    Called during module initialization to alert developers when the
    workaround can be safely removed.
    """
    status = check_workaround_still_needed()

    if not status["needed"]:
        warnings.warn(
            f"DEPRECATION: {status['reason']}\n\n"
            f"ACTION REQUIRED:\n{status['action']}",
            DeprecationWarning,
            stacklevel=3
        )
        logger.warning(
            f"⚠️  WORKAROUND DEPRECATED: {status['reason']}"
        )
        logger.warning(f"⚠️  ACTION: {status['action']}")
    else:
        logger.debug(f"Workaround status: {status['reason']}")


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
    # First check if the workaround is still needed
    _check_and_warn_if_deprecated()

    # Set the environment variable if needed
    if not is_weights_only_disabled():
        ensure_weights_only_disabled()


# Auto-initialize when module is imported
_init_module()
