"""
Model Detector - Check for new transcription and diarization models.

Checks HuggingFace and PyPI for available model updates and compares
against currently installed versions.
"""

from dataclasses import dataclass
from enum import Enum
from typing import List, Optional
from datetime import datetime


class MigrationType(Enum):
    """Type of migration required for a model upgrade."""
    CONFIG_ONLY = "config_only"  # Just change .env setting
    CODE_CHANGE = "code_change"  # Requires code modifications


@dataclass
class ModelUpgrade:
    """Represents an available model upgrade."""
    category: str  # "transcription" or "diarization"
    current_version: str
    available_version: str
    model_name: str
    release_date: Optional[datetime]
    migration_type: MigrationType
    notes: str


class ModelDetector:
    """Detects available model upgrades from HuggingFace and PyPI."""

    def __init__(self):
        """Initialize the model detector."""
        pass

    def check_transcription_models(self) -> List[ModelUpgrade]:
        """Check for new Whisper model versions on HuggingFace."""
        # TODO: Implement in Week 1
        raise NotImplementedError("Will be implemented in Task 1.4")

    def check_diarization_models(self) -> List[ModelUpgrade]:
        """Check for new pyannote.audio versions on PyPI."""
        # TODO: Implement in Week 1
        raise NotImplementedError("Will be implemented in Task 1.4")

    def get_all_upgrades(self) -> List[ModelUpgrade]:
        """Get all available model upgrades."""
        upgrades = []
        upgrades.extend(self.check_transcription_models())
        upgrades.extend(self.check_diarization_models())
        return upgrades

    def get_current_versions(self) -> dict:
        """Get currently installed model versions."""
        # TODO: Implement in Week 1
        raise NotImplementedError("Will be implemented in Task 1.4")
