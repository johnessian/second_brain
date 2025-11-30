"""
Model Detector - Check for new transcription and diarization models.

Checks HuggingFace and PyPI for available model updates and compares
against currently installed versions.
"""

import logging
import importlib.metadata
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Dict, Any
from datetime import datetime

import requests

from backend.config import settings

logger = logging.getLogger(__name__)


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

    def __str__(self) -> str:
        return f"{self.model_name}: {self.current_version} -> {self.available_version}"


class ModelDetector:
    """Detects available model upgrades from HuggingFace and PyPI."""

    # Known Whisper models to check
    WHISPER_MODELS = [
        "large-v2",
        "large-v3",
        "large-v3-turbo",
        "distil-large-v3",
    ]

    # HuggingFace API endpoints
    HF_API_BASE = "https://huggingface.co/api/models"

    # PyPI API endpoint
    PYPI_API = "https://pypi.org/pypi"

    def __init__(self):
        """Initialize the model detector."""
        self._current_versions = None

    def get_current_versions(self) -> Dict[str, Any]:
        """Get currently installed model versions.

        Returns:
            Dict with keys: whisper_model, whisperx_version, pyannote_version
        """
        if self._current_versions is not None:
            return self._current_versions

        versions = {
            "whisper_model": settings.WHISPER_MODEL_SIZE,
            "whisperx_version": self._get_package_version("whisperx"),
            "pyannote_version": self._get_package_version("pyannote.audio"),
        }

        self._current_versions = versions
        return versions

    def _get_package_version(self, package_name: str) -> str:
        """Get installed version of a Python package."""
        try:
            return importlib.metadata.version(package_name)
        except Exception:
            return "unknown"

    def check_transcription_models(self) -> List[ModelUpgrade]:
        """Check for available Whisper model versions.

        Returns:
            List of ModelUpgrade for available Whisper models
        """
        upgrades = []
        current = self.get_current_versions()
        current_model = current["whisper_model"]

        for model_name in self.WHISPER_MODELS:
            if model_name == current_model:
                continue  # Skip current model

            # Check if model is available on HuggingFace
            model_info = self._check_hf_model_exists(model_name)

            if model_info["exists"]:
                upgrade = ModelUpgrade(
                    category="transcription",
                    current_version=current_model,
                    available_version=model_name,
                    model_name=f"whisper-{model_name}",
                    release_date=model_info.get("last_modified"),
                    migration_type=MigrationType.CONFIG_ONLY,  # Model change is just config
                    notes=self._get_model_notes(model_name),
                )
                upgrades.append(upgrade)

        return upgrades

    def _check_hf_model_exists(self, model_name: str) -> Dict[str, Any]:
        """Check if a Whisper model exists on HuggingFace.

        Checks both openai/whisper-* and Systran/faster-whisper-* namespaces.
        """
        result = {"exists": False, "last_modified": None}

        # Try different HuggingFace model paths
        hf_paths = [
            f"openai/whisper-{model_name}",
            f"Systran/faster-whisper-{model_name}",
            f"distil-whisper/distil-{model_name}" if "distil" in model_name else None,
        ]

        for path in hf_paths:
            if path is None:
                continue

            try:
                response = requests.get(
                    f"{self.HF_API_BASE}/{path}",
                    timeout=10,
                )
                if response.status_code == 200:
                    data = response.json()
                    result["exists"] = True
                    if "lastModified" in data:
                        result["last_modified"] = datetime.fromisoformat(
                            data["lastModified"].replace("Z", "+00:00")
                        )
                    return result
            except Exception as e:
                logger.debug(f"Failed to check HF model {path}: {e}")
                continue

        # If HF API fails, assume models exist (they're standard Whisper models)
        result["exists"] = True
        return result

    def _get_model_notes(self, model_name: str) -> str:
        """Get notes about a specific Whisper model."""
        notes = {
            "large-v2": "Current stable baseline. Good accuracy, reasonable speed.",
            "large-v3": "Improved accuracy but may have hallucination issues.",
            "large-v3-turbo": "6x faster than large-v2 with ~99% accuracy. Recommended for production.",
            "distil-large-v3": "Fastest option. Uses relative timestamps only.",
        }
        return notes.get(model_name, "")

    def check_diarization_models(self) -> List[ModelUpgrade]:
        """Check for new pyannote.audio versions on PyPI.

        Returns:
            List of ModelUpgrade for available pyannote upgrades
        """
        upgrades = []
        current = self.get_current_versions()
        current_version = current["pyannote_version"]

        # Check PyPI for pyannote.audio
        pypi_info = self._check_pypi_version("pyannote.audio")

        if pypi_info["exists"] and pypi_info["latest_version"]:
            latest = pypi_info["latest_version"]

            # Compare versions
            if self._is_newer_version(latest, current_version):
                # Determine migration type
                migration_type = self._determine_pyannote_migration_type(
                    current_version, latest
                )

                upgrade = ModelUpgrade(
                    category="diarization",
                    current_version=current_version,
                    available_version=latest,
                    model_name="pyannote.audio",
                    release_date=pypi_info.get("release_date"),
                    migration_type=migration_type,
                    notes=self._get_pyannote_notes(current_version, latest),
                )
                upgrades.append(upgrade)

        return upgrades

    def _check_pypi_version(self, package_name: str) -> Dict[str, Any]:
        """Check PyPI for latest package version."""
        result = {
            "exists": False,
            "latest_version": None,
            "release_date": None,
        }

        try:
            response = requests.get(
                f"{self.PYPI_API}/{package_name}/json",
                timeout=10,
            )
            if response.status_code == 200:
                data = response.json()
                result["exists"] = True
                result["latest_version"] = data["info"]["version"]

                # Get release date for latest version
                releases = data.get("releases", {})
                latest_release = releases.get(result["latest_version"], [])
                if latest_release:
                    upload_time = latest_release[0].get("upload_time")
                    if upload_time:
                        result["release_date"] = datetime.fromisoformat(upload_time)

        except Exception as e:
            logger.debug(f"Failed to check PyPI for {package_name}: {e}")

        return result

    def _is_newer_version(self, version1: str, version2: str) -> bool:
        """Check if version1 is newer than version2.

        Uses simple version comparison (works for most semver-like versions).
        """
        try:
            from packaging import version
            return version.parse(version1) > version.parse(version2)
        except Exception:
            # Fallback to string comparison
            return version1 > version2

    def _determine_pyannote_migration_type(
        self, current: str, new: str
    ) -> MigrationType:
        """Determine if pyannote upgrade requires code changes.

        Major version changes (e.g., 3.x -> 4.x) require code changes.
        Minor/patch updates may be config-only.
        """
        try:
            current_major = int(current.split(".")[0])
            new_major = int(new.split(".")[0])

            if new_major > current_major:
                # Major version change requires code changes
                return MigrationType.CODE_CHANGE
            else:
                # Minor/patch could be simple
                return MigrationType.CONFIG_ONLY

        except Exception:
            # When in doubt, assume code changes needed
            return MigrationType.CODE_CHANGE

    def _get_pyannote_notes(self, current: str, new: str) -> str:
        """Get notes about pyannote upgrade."""
        try:
            current_major = int(current.split(".")[0])
            new_major = int(new.split(".")[0])

            if new_major > current_major:
                return (
                    f"Major version upgrade ({current_major}.x -> {new_major}.x). "
                    "Requires code changes. See docs/PYANNOTE_4_MIGRATION_NOTES.md"
                )
            else:
                return "Minor/patch upgrade. May be applied with minimal changes."

        except Exception:
            return "Version upgrade available."

    def get_all_upgrades(self) -> List[ModelUpgrade]:
        """Get all available model upgrades.

        Returns:
            Combined list of transcription and diarization upgrades
        """
        upgrades = []

        logger.info("Checking for transcription model upgrades...")
        upgrades.extend(self.check_transcription_models())

        logger.info("Checking for diarization model upgrades...")
        upgrades.extend(self.check_diarization_models())

        return upgrades

    def format_upgrades_table(self, upgrades: Optional[List[ModelUpgrade]] = None) -> str:
        """Format upgrades as a nice table for console output.

        Args:
            upgrades: List of upgrades (if None, fetches all)

        Returns:
            Formatted string table
        """
        if upgrades is None:
            upgrades = self.get_all_upgrades()

        if not upgrades:
            return "No model updates available."

        lines = []
        lines.append("=" * 65)
        lines.append("MODEL UPDATES AVAILABLE")
        lines.append("=" * 65)

        # Group by category
        transcription = [u for u in upgrades if u.category == "transcription"]
        diarization = [u for u in upgrades if u.category == "diarization"]

        if transcription:
            lines.append("")
            lines.append("TRANSCRIPTION MODELS:")
            lines.append("-" * 65)
            current = self.get_current_versions()["whisper_model"]
            lines.append(f"  Current: {current}")
            available = ", ".join(u.available_version for u in transcription)
            lines.append(f"  Available: {available}")
            lines.append("")
            for upgrade in transcription:
                migration = "SIMPLE" if upgrade.migration_type == MigrationType.CONFIG_ONLY else "COMPLEX"
                lines.append(f"  - {upgrade.model_name}: [{migration}]")
                if upgrade.notes:
                    lines.append(f"    {upgrade.notes}")

        if diarization:
            lines.append("")
            lines.append("DIARIZATION MODELS:")
            lines.append("-" * 65)
            for upgrade in diarization:
                lines.append(f"  Current: pyannote.audio {upgrade.current_version}")
                lines.append(f"  Available: pyannote.audio {upgrade.available_version}")
                if upgrade.release_date:
                    lines.append(f"  Released: {upgrade.release_date.strftime('%Y-%m-%d')}")
                migration = "SIMPLE" if upgrade.migration_type == MigrationType.CONFIG_ONLY else "COMPLEX"
                lines.append(f"  Migration: {migration}")
                if upgrade.notes:
                    lines.append(f"  Note: {upgrade.notes}")

        lines.append("")
        lines.append("=" * 65)

        return "\n".join(lines)


# CLI helper for quick testing
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    detector = ModelDetector()

    print("\nCurrent Versions:")
    print("-" * 40)
    versions = detector.get_current_versions()
    for key, value in versions.items():
        print(f"  {key}: {value}")

    print("\n")
    print(detector.format_upgrades_table())
