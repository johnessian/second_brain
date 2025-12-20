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


class ProductionMigrator(SimpleMigrator):
    """Migrate production environment based on benchmark results.

    Extends SimpleMigrator to handle package upgrades, not just config changes.
    Phase 14.5 addition.
    """

    REQUIREMENTS_BACKUP_DIR = "benchmarking/backups/requirements"

    def __init__(
        self,
        production_venv: Optional[Path] = None,
        env_path: str = "backend/.env"
    ):
        """Initialize the production migrator.

        Args:
            production_venv: Path to production venv. Defaults to backend/venv.
            env_path: Path to .env file.
        """
        super().__init__(env_path=env_path)
        self.production_venv = Path(production_venv or "backend/venv")
        self.requirements_backup_dir = Path(self.REQUIREMENTS_BACKUP_DIR)
        self.requirements_backup_dir.mkdir(parents=True, exist_ok=True)

    def get_production_pip(self) -> Path:
        """Get path to pip in production venv."""
        return self.production_venv / "bin" / "pip"

    def backup_requirements(self) -> str:
        """Create backup of current requirements.

        Returns:
            Path to backup file.
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = self.requirements_backup_dir / f"requirements_backup_{timestamp}.txt"

        pip_path = self.get_production_pip()

        import subprocess
        result = subprocess.run(
            [str(pip_path), "freeze"],
            capture_output=True,
            text=True,
            timeout=120
        )

        if result.returncode != 0:
            raise RuntimeError(f"Failed to capture requirements: {result.stderr}")

        backup_path.write_text(result.stdout)
        logger.info(f"Created requirements backup at {backup_path}")
        return str(backup_path)

    def migrate_component(
        self,
        component: str,
        target_version: str,
        comparison_result: Optional[Dict[str, Any]] = None
    ) -> MigrationResult:
        """Upgrade component in production venv.

        Steps:
        1. Backup current requirements
        2. pip install --upgrade <component>>=<version>
        3. Verify installation
        4. Run sanity check
        5. Rollback on failure

        Args:
            component: Package name (e.g., "pyannote.audio").
            target_version: Version to upgrade to.
            comparison_result: Optional benchmark comparison data.

        Returns:
            MigrationResult with status and details.
        """
        import subprocess

        pip_path = self.get_production_pip()

        # Validate pip exists
        if not pip_path.exists():
            return MigrationResult(
                status=MigrationStatus.FAILED,
                message=f"Production pip not found: {pip_path}"
            )

        try:
            # Step 1: Backup requirements
            backup_path = self.backup_requirements()
            self.console.print(f"[dim]Created backup: {backup_path}[/dim]")

            # Step 2: Get current version for rollback
            current_version = self._get_package_version(component)
            self.console.print(f"[dim]Current version: {component} {current_version or 'unknown'}[/dim]")

            # Step 3: Upgrade the component
            upgrade_spec = f"{component}>={target_version}"
            self.console.print(f"[cyan]Upgrading: {upgrade_spec}[/cyan]")

            result = subprocess.run(
                [str(pip_path), "install", "--upgrade", upgrade_spec],
                capture_output=True,
                text=True,
                timeout=600  # 10 minutes
            )

            if result.returncode != 0:
                logger.error(f"pip upgrade failed: {result.stderr}")
                return MigrationResult(
                    status=MigrationStatus.FAILED,
                    message=f"pip upgrade failed: {result.stderr[:200]}",
                    backup_path=backup_path
                )

            # Step 4: Verify installation
            new_version = self._get_package_version(component)
            if not self._verify_migration(component, target_version, new_version):
                # Rollback
                self._rollback_component(component, current_version, backup_path)
                return MigrationResult(
                    status=MigrationStatus.ROLLED_BACK,
                    message=f"Version verification failed. Expected >={target_version}, got {new_version}",
                    backup_path=backup_path
                )

            # Step 5: Run sanity check (import test)
            if not self._sanity_check(component):
                self._rollback_component(component, current_version, backup_path)
                return MigrationResult(
                    status=MigrationStatus.ROLLED_BACK,
                    message="Sanity check failed after upgrade. Rolled back.",
                    backup_path=backup_path
                )

            changes = [f"{component}: {current_version or 'unknown'} -> {new_version}"]

            return MigrationResult(
                status=MigrationStatus.SUCCESS,
                message=f"Successfully upgraded {component} to {new_version}",
                backup_path=backup_path,
                changes_made=changes
            )

        except subprocess.TimeoutExpired:
            return MigrationResult(
                status=MigrationStatus.FAILED,
                message="Migration timed out",
                backup_path=backup_path if 'backup_path' in locals() else None
            )

        except Exception as e:
            logger.exception(f"Migration failed: {e}")
            return MigrationResult(
                status=MigrationStatus.FAILED,
                message=str(e),
                backup_path=backup_path if 'backup_path' in locals() else None
            )

    def _get_package_version(self, package: str) -> Optional[str]:
        """Get installed version of a package.

        Args:
            package: Package name.

        Returns:
            Version string or None if not installed.
        """
        import subprocess

        pip_path = self.get_production_pip()

        try:
            result = subprocess.run(
                [str(pip_path), "show", package],
                capture_output=True,
                text=True,
                timeout=30
            )
            if result.returncode == 0:
                for line in result.stdout.splitlines():
                    if line.startswith("Version:"):
                        return line.split(":", 1)[1].strip()
        except Exception as e:
            logger.debug(f"Could not get version of {package}: {e}")

        return None

    def _verify_migration(
        self,
        package: str,
        min_version: str,
        actual_version: Optional[str]
    ) -> bool:
        """Verify migration succeeded.

        Args:
            package: Package name.
            min_version: Minimum expected version.
            actual_version: Actual installed version.

        Returns:
            True if migration is valid.
        """
        if not actual_version:
            return False

        # Simple version comparison (could be improved with packaging.version)
        try:
            from packaging import version
            return version.parse(actual_version) >= version.parse(min_version)
        except ImportError:
            # Fallback: just check if version string looks valid
            return actual_version != ""

    def _sanity_check(self, package: str) -> bool:
        """Run basic import test to verify package works.

        Args:
            package: Package name.

        Returns:
            True if sanity check passes.
        """
        import subprocess

        python_path = self.production_venv / "bin" / "python"

        # Build import statement based on package
        import_name = package.replace(".", "_").replace("-", "_")
        if package == "pyannote.audio":
            import_name = "pyannote.audio"

        try:
            result = subprocess.run(
                [str(python_path), "-c", f"import {import_name}; print('OK')"],
                capture_output=True,
                text=True,
                timeout=60
            )
            return result.returncode == 0 and "OK" in result.stdout
        except Exception as e:
            logger.warning(f"Sanity check failed: {e}")
            return False

    def _rollback_component(
        self,
        package: str,
        previous_version: Optional[str],
        backup_path: str
    ) -> bool:
        """Rollback to previous version.

        Args:
            package: Package name.
            previous_version: Version to rollback to.
            backup_path: Path to requirements backup.

        Returns:
            True if rollback successful.
        """
        import subprocess

        pip_path = self.get_production_pip()

        if previous_version:
            # Try to reinstall specific version
            try:
                result = subprocess.run(
                    [str(pip_path), "install", f"{package}=={previous_version}"],
                    capture_output=True,
                    text=True,
                    timeout=600
                )
                if result.returncode == 0:
                    logger.info(f"Rolled back {package} to {previous_version}")
                    return True
            except Exception as e:
                logger.warning(f"Version-specific rollback failed: {e}")

        # Fallback: reinstall from backup
        logger.info(f"Attempting full rollback from {backup_path}")
        try:
            result = subprocess.run(
                [str(pip_path), "install", "-r", backup_path],
                capture_output=True,
                text=True,
                timeout=1800  # 30 minutes
            )
            return result.returncode == 0
        except Exception as e:
            logger.error(f"Full rollback failed: {e}")
            return False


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
