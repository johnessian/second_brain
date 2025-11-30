"""
Migrator - Handle model migrations.

Two migration paths:
- SimpleMigrator: For config-only changes (one-click automatic)
- ComplexMigrationReporter: For code changes (report only, no auto-migration)
"""

from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Any
from pathlib import Path
import shutil
from datetime import datetime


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
    changes_made: List[str] = None

    def __post_init__(self):
        if self.changes_made is None:
            self.changes_made = []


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

    def __init__(self, env_path: str = "backend/.env"):
        """Initialize the simple migrator.

        Args:
            env_path: Path to .env file
        """
        self.env_path = Path(env_path)
        self.backup_dir = Path(self.BACKUP_DIR)
        self.backup_dir.mkdir(parents=True, exist_ok=True)

    def can_migrate(self, upgrade: Dict[str, Any]) -> bool:
        """Check if migration is simple (config change only).

        Returns:
            True if migration only requires .env change
        """
        migration_type = upgrade.get("migration_type", "code_change")
        return migration_type == "config_only"

    def backup_env(self) -> str:
        """Create backup of current .env file.

        Returns:
            Path to backup file
        """
        if not self.env_path.exists():
            raise FileNotFoundError(f".env file not found: {self.env_path}")

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = self.backup_dir / f".env.backup_{timestamp}"
        shutil.copy(self.env_path, backup_path)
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
            return False

        shutil.copy(backup, self.env_path)
        return True

    def migrate(self, upgrade: Dict[str, Any]) -> MigrationResult:
        """Perform config-only migration with backup.

        Steps:
        1. Backup .env
        2. Update config parameter
        3. Run verification test
        4. Report success or rollback

        Args:
            upgrade: Upgrade details with new value

        Returns:
            MigrationResult with status and details
        """
        # TODO: Implement in Week 4
        raise NotImplementedError("Will be implemented in Task 4.2")

    def verify_migration(self) -> bool:
        """Run verification test after migration.

        Returns:
            True if verification passes
        """
        # TODO: Implement in Week 4
        raise NotImplementedError("Will be implemented in Task 4.2")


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

    def generate_guide(
        self,
        upgrade: Dict[str, Any],
        sandbox_notes: List[str]
    ) -> str:
        """Create detailed migration documentation.

        Combines:
        - Findings from sandbox implementation
        - Step-by-step guide
        - Code examples from sandbox

        Args:
            upgrade: Upgrade details
            sandbox_notes: API notes collected during sandbox testing

        Returns:
            Markdown-formatted migration guide
        """
        # TODO: Implement in Week 4
        raise NotImplementedError("Will be implemented in Task 4.2")

    def display_guide(self, guide: str) -> None:
        """Display migration guide in console.

        Uses rich library for formatting.

        Args:
            guide: Markdown-formatted migration guide
        """
        # TODO: Implement in Week 4
        raise NotImplementedError("Will be implemented in Task 4.2")

    def save_guide(self, guide: str, output_path: Optional[str] = None) -> str:
        """Save migration guide to file.

        Args:
            guide: Markdown-formatted migration guide
            output_path: Custom output path

        Returns:
            Path to saved guide
        """
        if output_path is None:
            output_path = self.notes_path

        output = Path(output_path)
        output.write_text(guide)
        return str(output)
