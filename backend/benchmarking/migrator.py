"""
Migrator - Handle model migrations.

Two migration paths:
- SimpleMigrator: For config-only changes (one-click automatic)
- ComplexMigrationReporter: For code changes (report only, no auto-migration)

Week 4 Task 4.2: Migration System
"""

import re
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Any
from pathlib import Path
import shutil
from datetime import datetime

from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich import box

logger = logging.getLogger(__name__)


class MigrationStatus(Enum):
    """Status of a migration attempt."""
    SUCCESS = "success"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"
    NOT_APPLICABLE = "not_applicable"


@dataclass
class MigrationResult:
    """Result of a migration attempt."""
    status: MigrationStatus
    message: str
    backup_path: Optional[str] = None
    changes_made: List[str] = field(default_factory=list)


class SimpleMigrator:
    """Handles simple config-only migrations.

    Only for changes that just require updating .env file:
    - WHISPER_MODEL_SIZE changes
    - Other config parameter changes

    Does NOT handle:
    - Code changes
    - requirements.txt updates (beyond version bumps)
    - API migrations
    """

    BACKUP_DIR = "benchmarking/backups"

    # Config keys that can be safely migrated
    SAFE_CONFIG_KEYS = {
        "WHISPER_MODEL_SIZE": {
            "valid_values": ["large-v2", "large-v3", "large-v3-turbo", "distil-large-v3"],
            "description": "Whisper model size for transcription",
        },
        "WHISPER_COMPUTE_TYPE": {
            "valid_values": ["float16", "float32", "int8"],
            "description": "Compute type for Whisper model",
        },
    }

    def __init__(self, env_path: str = "backend/.env"):
        """Initialize the simple migrator.

        Args:
            env_path: Path to .env file
        """
        self.env_path = Path(env_path)
        self.backup_dir = Path(self.BACKUP_DIR)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.console = Console()

    def can_migrate(self, upgrade: Dict[str, Any]) -> bool:
        """Check if migration is simple (config change only).

        Args:
            upgrade: Dict with upgrade details

        Returns:
            True if migration only requires .env change
        """
        migration_type = upgrade.get("migration_type", "code_change")
        return migration_type == "config_only"

    def backup_env(self) -> str:
        """Create backup of current .env file.

        Returns:
            Path to backup file

        Raises:
            FileNotFoundError: If .env file doesn't exist
        """
        if not self.env_path.exists():
            raise FileNotFoundError(f".env file not found: {self.env_path}")

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = self.backup_dir / f".env.backup_{timestamp}"
        shutil.copy(self.env_path, backup_path)
        logger.info(f"Created .env backup at {backup_path}")
        return str(backup_path)

    def rollback(self, backup_path: str) -> bool:
        """Restore .env from backup.

        Args:
            backup_path: Path to backup file

        Returns:
            True if rollback successful
        """
        backup = Path(backup_path)
        if not backup.exists():
            logger.error(f"Backup file not found: {backup_path}")
            return False

        shutil.copy(backup, self.env_path)
        logger.info(f"Rolled back .env from {backup_path}")
        return True

    def migrate(self, upgrade: Dict[str, Any]) -> MigrationResult:
        """Perform config-only migration with backup.

        Steps:
        1. Validate upgrade is config-only
        2. Backup .env
        3. Update config parameter
        4. Run verification test
        5. Report success or rollback

        Args:
            upgrade: Upgrade details with config_key and new_value

        Returns:
            MigrationResult with status and details
        """
        config_key = upgrade.get("config_key")
        new_value = upgrade.get("new_value")

        if not config_key or not new_value:
            return MigrationResult(
                status=MigrationStatus.FAILED,
                message="Missing config_key or new_value in upgrade"
            )

        # Validate config key is safe to migrate
        if config_key not in self.SAFE_CONFIG_KEYS:
            return MigrationResult(
                status=MigrationStatus.NOT_APPLICABLE,
                message=f"Config key '{config_key}' is not a safe migration target"
            )

        # Validate new value
        valid_values = self.SAFE_CONFIG_KEYS[config_key].get("valid_values", [])
        if valid_values and new_value not in valid_values:
            return MigrationResult(
                status=MigrationStatus.FAILED,
                message=f"Invalid value '{new_value}' for {config_key}. Valid: {valid_values}"
            )

        try:
            # Step 1: Backup .env
            backup_path = self.backup_env()

            # Step 2: Read current .env
            env_content = self.env_path.read_text()

            # Step 3: Update the config value
            old_value = None
            pattern = rf'^{config_key}=(.*)$'
            match = re.search(pattern, env_content, re.MULTILINE)

            if match:
                old_value = match.group(1).strip()
                new_content = re.sub(
                    pattern,
                    f'{config_key}={new_value}',
                    env_content,
                    flags=re.MULTILINE
                )
            else:
                # Add new key if not exists
                new_content = env_content.rstrip() + f'\n{config_key}={new_value}\n'

            # Step 4: Write updated .env
            self.env_path.write_text(new_content)

            # Step 5: Verify migration
            if self.verify_migration(config_key, new_value):
                changes = [f"{config_key}: {old_value or '(not set)'} → {new_value}"]
                return MigrationResult(
                    status=MigrationStatus.SUCCESS,
                    message=f"Successfully migrated {config_key} to {new_value}",
                    backup_path=backup_path,
                    changes_made=changes
                )
            else:
                # Rollback on verification failure
                self.rollback(backup_path)
                return MigrationResult(
                    status=MigrationStatus.ROLLED_BACK,
                    message="Verification failed after migration. Rolled back to previous state.",
                    backup_path=backup_path
                )

        except Exception as e:
            logger.error(f"Migration failed: {e}")
            if 'backup_path' in locals():
                self.rollback(backup_path)
            return MigrationResult(
                status=MigrationStatus.FAILED,
                message=str(e),
                backup_path=backup_path if 'backup_path' in locals() else None
            )

    def verify_migration(self, config_key: str, expected_value: str) -> bool:
        """Run verification test after migration.

        Args:
            config_key: Config key that was changed
            expected_value: Expected value after migration

        Returns:
            True if verification passes
        """
        try:
            # Read .env and verify value
            env_content = self.env_path.read_text()
            pattern = rf'^{config_key}=(.*)$'
            match = re.search(pattern, env_content, re.MULTILINE)

            if match:
                actual_value = match.group(1).strip()
                return actual_value == expected_value

            return False

        except Exception as e:
            logger.error(f"Verification failed: {e}")
            return False

    def get_current_value(self, config_key: str) -> Optional[str]:
        """Get current value of a config key from .env.

        Args:
            config_key: Config key to look up

        Returns:
            Current value or None if not found
        """
        if not self.env_path.exists():
            return None

        env_content = self.env_path.read_text()
        pattern = rf'^{config_key}=(.*)$'
        match = re.search(pattern, env_content, re.MULTILINE)

        if match:
            return match.group(1).strip()
        return None


class ComplexMigrationReporter:
    """Generates migration guide for complex changes.

    For changes requiring code modifications:
    - Pyannote 3.4.0 -> 4.0
    - API changes
    - Dependency updates

    Does NOT automatically apply changes.
    """

    def __init__(self, notes_path: str = "docs/PYANNOTE_4_MIGRATION_NOTES.md"):
        """Initialize the complex migration reporter.

        Args:
            notes_path: Path to migration notes document
        """
        self.notes_path = Path(notes_path)
        self.console = Console()

    def generate_guide(
        self,
        upgrade: Dict[str, Any],
        sandbox_notes: List[str],
        benchmark_results: Optional[Dict[str, Any]] = None
    ) -> str:
        """Create detailed migration documentation.

        Combines:
        - Findings from sandbox implementation
        - Step-by-step guide
        - Code examples from sandbox
        - Benchmark results if available

        Args:
            upgrade: Upgrade details
            sandbox_notes: API notes collected during sandbox testing
            benchmark_results: Optional benchmark comparison data

        Returns:
            Markdown-formatted migration guide
        """
        current_version = upgrade.get("current_version", "unknown")
        target_version = upgrade.get("target_version", "unknown")
        model_type = upgrade.get("model_type", "Unknown Model")

        # Build the guide
        sections = []

        # Header
        sections.append(f"# Migration Guide: {model_type}")
        sections.append(f"\n**From:** {current_version}")
        sections.append(f"**To:** {target_version}")
        sections.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        sections.append("\n---\n")

        # Benchmark Summary (if available)
        if benchmark_results:
            sections.append("## Benchmark Summary\n")
            sections.append(self._format_benchmark_summary(benchmark_results))
            sections.append("")

        # API Notes from Sandbox
        if sandbox_notes:
            sections.append("## API Changes Discovered\n")
            sections.append("The following changes were discovered during sandbox testing:\n")
            for note in sandbox_notes:
                sections.append(f"- {note}")
            sections.append("")

        # Migration Steps
        sections.append("## Migration Steps\n")
        steps = upgrade.get("migration_steps", [])
        if steps:
            for i, step in enumerate(steps, 1):
                sections.append(f"### Step {i}: {step.get('title', 'Unknown')}\n")
                sections.append(step.get("description", ""))
                if step.get("code_before"):
                    sections.append("\n**Before:**\n```python")
                    sections.append(step["code_before"])
                    sections.append("```\n")
                if step.get("code_after"):
                    sections.append("**After:**\n```python")
                    sections.append(step["code_after"])
                    sections.append("```\n")
        else:
            # Default pyannote 4.0 migration steps
            sections.extend(self._get_pyannote_migration_steps())

        # Testing Checklist
        sections.append("## Testing Checklist\n")
        sections.append("- [ ] Install updated dependencies")
        sections.append("- [ ] Update code as per steps above")
        sections.append("- [ ] Run unit tests")
        sections.append("- [ ] Test with sample audio file")
        sections.append("- [ ] Verify speaker count accuracy")
        sections.append("- [ ] Verify no memory leaks")
        sections.append("- [ ] Compare output quality with previous version")
        sections.append("")

        # Rollback Plan
        sections.append("## Rollback Plan\n")
        sections.append("If issues are discovered after migration:\n")
        sections.append("1. Revert requirements.txt changes")
        sections.append("2. Revert code changes using git")
        sections.append("3. Run `pip install -r requirements.txt`")
        sections.append("4. Restart the application")
        sections.append("")

        return "\n".join(sections)

    def _format_benchmark_summary(self, results: Dict[str, Any]) -> str:
        """Format benchmark results for the guide."""
        lines = []

        spkr_improvement = results.get("speaker_accuracy_improvement", 0)
        boundary_improvement = results.get("boundary_improvement", 0)

        lines.append(f"| Metric | Current | After Migration | Improvement |")
        lines.append(f"|--------|---------|-----------------|-------------|")

        if spkr_improvement:
            current = results.get("current_speaker_accuracy", "N/A")
            after = results.get("new_speaker_accuracy", "N/A")
            lines.append(f"| Speaker Accuracy | {current} | {after} | +{spkr_improvement:.0%} |")

        if boundary_improvement:
            current = results.get("current_boundary", "N/A")
            after = results.get("new_boundary", "N/A")
            lines.append(f"| Boundary Score | {current}/10 | {after}/10 | +{boundary_improvement:.1f} |")

        return "\n".join(lines)

    def _get_pyannote_migration_steps(self) -> List[str]:
        """Get default pyannote 4.0 migration steps."""
        return [
            "### Step 1: Update Dependencies\n",
            "Update `requirements.txt`:\n",
            "```diff",
            "- pyannote.audio==3.4.0",
            "+ pyannote.audio>=4.0.0",
            "```\n",
            "Then run:\n```bash",
            "pip install -r requirements.txt",
            "```\n",

            "### Step 2: Update Authentication Parameter\n",
            "In `backend/transcription.py`, change:\n",
            "```python",
            "# Before (3.x)",
            "pipeline = DiarizationPipeline(use_auth_token=HF_TOKEN, device=DEVICE)",
            "",
            "# After (4.0)",
            "from pyannote.audio import Pipeline",
            "pipeline = Pipeline.from_pretrained(",
            '    "pyannote/speaker-diarization-community-1",',
            "    token=HF_TOKEN  # Note: 'token' not 'use_auth_token'",
            ").to(torch.device(DEVICE))",
            "```\n",

            "### Step 3: Use Exclusive Diarization\n",
            "For cleaner, non-overlapping segments:\n",
            "```python",
            "output = pipeline(audio_path)",
            "",
            "# Use exclusive mode for cleaner boundaries",
            "diarization = output.exclusive_speaker_diarization",
            "```\n",

            "### Step 4: Update Output Conversion\n",
            "If using with WhisperX:\n",
            "```python",
            "def _convert_to_dataframe(diarization):",
            '    """Convert pyannote Annotation to DataFrame."""',
            "    import pandas as pd",
            "    records = []",
            "    for segment, track, speaker in diarization.itertracks(yield_label=True):",
            "        records.append({",
            '            "start": segment.start,',
            '            "end": segment.end,',
            '            "speaker": speaker',
            "        })",
            "    return pd.DataFrame(records)",
            "```\n",
        ]

    def display_guide(self, guide: str) -> None:
        """Display migration guide in console.

        Uses rich library for formatting.

        Args:
            guide: Markdown-formatted migration guide
        """
        self.console.print()
        self.console.print(
            Panel(
                Markdown(guide),
                title="[bold yellow]COMPLEX MIGRATION GUIDE[/bold yellow]",
                border_style="yellow",
                box=box.ROUNDED,
                padding=(1, 2)
            )
        )

    def save_guide(self, guide: str, output_path: Optional[str] = None) -> str:
        """Save migration guide to file.

        Args:
            guide: Markdown-formatted migration guide
            output_path: Custom output path

        Returns:
            Path to saved guide
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = f"docs/MIGRATION_GUIDE_{timestamp}.md"

        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(guide)

        self.console.print(f"\n[dim]Migration guide saved to:[/dim] {output_path}")
        return str(output)

    def display_summary(self, upgrade: Dict[str, Any]) -> None:
        """Display a brief summary of the complex migration.

        Args:
            upgrade: Upgrade details
        """
        self.console.print()
        self.console.print(
            Panel(
                f"[bold yellow]⚠️  COMPLEX MIGRATION REQUIRED[/bold yellow]\n\n"
                f"[bold]Model:[/bold] {upgrade.get('model_type', 'Unknown')}\n"
                f"[bold]From:[/bold] {upgrade.get('current_version', 'Unknown')}\n"
                f"[bold]To:[/bold] {upgrade.get('target_version', 'Unknown')}\n\n"
                "[dim]This migration requires code changes and cannot be auto-applied.[/dim]\n"
                f"[dim]See: {self.notes_path} for full migration guide.[/dim]",
                title="[bold yellow]Migration Summary[/bold yellow]",
                border_style="yellow"
            )
        )
