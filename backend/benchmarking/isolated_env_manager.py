"""
IsolatedEnvironmentManager - Manage isolated test virtual environments.

Phase 14.5: Enables testing component upgrades without modifying production.

Workflow:
1. Capture production versions via pip freeze
2. Create isolated test venv
3. Install production dependencies
4. Upgrade ONLY the test component
5. Provide execution environment variables (LD_LIBRARY_PATH for CUDA)
6. Cleanup after testing
"""

import logging
import os
import shutil
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

logger = logging.getLogger(__name__)


@dataclass
class EnvironmentInfo:
    """Information about a test environment."""

    component: str
    target_version: str
    venv_path: Path
    python_path: Path
    frozen_requirements_path: Path
    created_at: datetime
    production_version: str
    installed_version: Optional[str] = None


# Mapping of component names to pip package names and benchmark types
UPGRADEABLE_COMPONENTS = {
    "pyannote": {
        "package": "pyannote.audio",
        "upgrade_spec": "pyannote.audio>=4.0.0",
        "benchmark_type": "diarization",
        # WhisperX fork that supports pyannote 4.0 (PR #1243)
        # See: https://github.com/m-bain/whisperX/pull/1243
        "related_upgrades": [
            "git+https://github.com/sealambda/whisperX.git@feat/pyannote-audio-4"
        ],
    },
    "whisperx": {
        "package": "whisperx",
        "upgrade_spec": "whisperx",
        "benchmark_type": "transcription",
    },
    "faster-whisper": {
        "package": "faster-whisper",
        "upgrade_spec": "faster-whisper",
        "benchmark_type": "transcription",
    },
}


class IsolatedEnvironmentManager:
    """Manage isolated test virtual environments for upgrade testing.

    Creates temporary venvs with production dependencies + one upgraded component.
    Enables safe A/B testing of library upgrades.
    """

    TEST_ENVS_DIR = "benchmarking/test-envs"
    FROZEN_REQS_DIR = "benchmarking/frozen-requirements"

    def __init__(
        self,
        production_venv: Optional[Path] = None,
        project_root: Optional[Path] = None
    ):
        """Initialize the environment manager.

        Args:
            production_venv: Path to production virtual environment.
                            Defaults to backend/venv.
            project_root: Project root directory. Defaults to current working dir.
        """
        self.project_root = Path(project_root) if project_root else Path.cwd()
        self.production_venv = (
            Path(production_venv) if production_venv
            else self.project_root / "backend" / "venv"
        )
        self.test_envs_dir = self.project_root / self.TEST_ENVS_DIR
        self.frozen_reqs_dir = self.project_root / self.FROZEN_REQS_DIR
        self.console = Console()

        # Ensure directories exist
        self.test_envs_dir.mkdir(parents=True, exist_ok=True)
        self.frozen_reqs_dir.mkdir(parents=True, exist_ok=True)

    def get_production_python(self) -> Path:
        """Get path to Python interpreter in production venv."""
        return self.production_venv / "bin" / "python"

    def get_production_pip(self) -> Path:
        """Get path to pip in production venv."""
        return self.production_venv / "bin" / "pip"

    def get_package_version(self, package: str, venv_path: Optional[Path] = None) -> Optional[str]:
        """Get installed version of a package.

        Args:
            package: Package name (e.g., "pyannote.audio")
            venv_path: Venv to check. Defaults to production.

        Returns:
            Version string or None if not installed.
        """
        pip_path = (venv_path / "bin" / "pip") if venv_path else self.get_production_pip()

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
        except subprocess.TimeoutExpired:
            logger.warning(f"Timeout checking version of {package}")
        except Exception as e:
            logger.debug(f"Could not get version of {package}: {e}")

        return None

    # PyTorch packages that need special handling for CUDA versions
    PYTORCH_PACKAGES = {"torch", "torchvision", "torchaudio", "pytorch-triton"}

    def capture_production_versions(self) -> Path:
        """Run pip freeze in production venv and save to file.

        Handles:
        - Git/local installs (converted to flexible requirements)
        - CUDA-specific PyTorch packages (strips +cuXXX suffix)

        Returns:
            Path to frozen requirements file.

        Raises:
            RuntimeError: If pip freeze fails.
        """
        import re

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        frozen_path = self.frozen_reqs_dir / f"requirements-frozen-{timestamp}.txt"

        pip_path = self.get_production_pip()

        self.console.print("[dim]Capturing production package versions...[/dim]")

        try:
            result = subprocess.run(
                [str(pip_path), "freeze"],
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.returncode != 0:
                raise RuntimeError(f"pip freeze failed: {result.stderr}")

            # Sanitize requirements
            sanitized_lines = []
            converted_count = 0
            cuda_count = 0

            for line in result.stdout.splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue

                # Skip git/local installs (e.g., "package @ git+https://...")
                if " @ " in line:
                    package_name = line.split(" @ ")[0].strip()
                    sanitized_lines.append(f"{package_name}")
                    converted_count += 1
                    logger.debug(f"Converted git/local install: {package_name}")
                # Handle CUDA-specific versions (e.g., torch==2.8.0+cu128)
                elif "+cu" in line or "+rocm" in line:
                    # Strip CUDA/ROCm suffix: torch==2.8.0+cu128 -> torch==2.8.0
                    clean_line = re.sub(r'\+cu\d+', '', line)
                    clean_line = re.sub(r'\+rocm[\d.]*', '', clean_line)
                    sanitized_lines.append(clean_line)
                    cuda_count += 1
                    logger.debug(f"Stripped CUDA suffix: {line} -> {clean_line}")
                else:
                    sanitized_lines.append(line)

            frozen_path.write_text("\n".join(sanitized_lines) + "\n")

            package_count = len(sanitized_lines)
            logger.info(f"Captured {package_count} package versions to {frozen_path}")

            notes = []
            if converted_count > 0:
                notes.append(f"{converted_count} git/local")
            if cuda_count > 0:
                notes.append(f"{cuda_count} CUDA versions normalized")

            if notes:
                self.console.print(
                    f"  [green]\u2713[/green] Captured {package_count} packages "
                    f"([dim]{', '.join(notes)}[/dim])"
                )
            else:
                self.console.print(f"  [green]\u2713[/green] Captured {package_count} packages")

            return frozen_path

        except subprocess.TimeoutExpired:
            raise RuntimeError("pip freeze timed out after 120 seconds")

    def create_test_environment(
        self,
        component: str,
        target_version: Optional[str] = None,
        frozen_requirements: Optional[Path] = None
    ) -> EnvironmentInfo:
        """Create test venv with production deps + upgraded component.

        Args:
            component: Component to upgrade (e.g., "pyannote", "whisperx")
            target_version: Specific version to install. If None, uses latest.
            frozen_requirements: Path to frozen requirements. If None, captures fresh.

        Returns:
            EnvironmentInfo with details about the created environment.

        Raises:
            ValueError: If component is not in UPGRADEABLE_COMPONENTS.
            RuntimeError: If venv creation or installation fails.
        """
        if component not in UPGRADEABLE_COMPONENTS:
            valid = ", ".join(UPGRADEABLE_COMPONENTS.keys())
            raise ValueError(f"Unknown component '{component}'. Valid: {valid}")

        component_info = UPGRADEABLE_COMPONENTS[component]
        package_name = component_info["package"]

        # Get production version
        production_version = self.get_package_version(package_name)
        if not production_version:
            self.console.print(
                f"[yellow]Warning:[/yellow] Could not detect production version of {package_name}"
            )
            production_version = "unknown"

        # Determine target version string
        version_label = target_version or "latest"
        upgrade_spec = (
            f"{package_name}=={target_version}"
            if target_version
            else component_info["upgrade_spec"]
        )

        # Create unique venv path
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        venv_name = f"{component}-{version_label}-{timestamp}"
        venv_path = self.test_envs_dir / venv_name

        self.console.print(f"\n[bold]Creating test environment for {component}...[/bold]")
        self.console.print(f"  Target: {version_label}")
        self.console.print(f"  Path: {venv_path}")

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=self.console
        ) as progress:
            # Step 1: Capture frozen requirements if not provided
            if frozen_requirements is None:
                task = progress.add_task("Capturing production versions...", total=None)
                frozen_requirements = self.capture_production_versions()
                progress.update(task, completed=True)

            # Step 2: Create virtual environment
            task = progress.add_task("Creating virtual environment...", total=None)
            self._create_venv(venv_path)
            progress.update(task, completed=True)

            # Step 3: Install production dependencies
            task = progress.add_task("Installing production dependencies...", total=None)
            self._install_requirements(venv_path, frozen_requirements)
            progress.update(task, completed=True)

            # Step 4: Upgrade the specific component (and related packages)
            related_upgrades = component_info.get("related_upgrades", [])
            task_desc = f"Upgrading {component}..."
            if related_upgrades:
                task_desc = f"Upgrading {component} + {len(related_upgrades)} related package(s)..."
            task = progress.add_task(task_desc, total=None)
            self._upgrade_component(venv_path, upgrade_spec, related_upgrades)
            progress.update(task, completed=True)

        # Verify installation
        installed_version = self.get_package_version(package_name, venv_path)

        self.console.print(f"  [green]✓[/green] Test environment ready")
        self.console.print(f"    Production: {package_name} {production_version}")
        self.console.print(f"    Test:       {package_name} {installed_version}")

        # Show related package versions if any were installed
        if component_info.get("related_upgrades"):
            whisperx_version = self.get_package_version("whisperx", venv_path)
            prod_whisperx = self.get_package_version("whisperx", self.production_venv)
            if whisperx_version:
                self.console.print(f"    WhisperX:   {prod_whisperx} → {whisperx_version} (fork)")

        return EnvironmentInfo(
            component=component,
            target_version=version_label,
            venv_path=venv_path,
            python_path=venv_path / "bin" / "python",
            frozen_requirements_path=frozen_requirements,
            created_at=datetime.now(),
            production_version=production_version,
            installed_version=installed_version
        )

    def _create_venv(self, venv_path: Path) -> None:
        """Create a new virtual environment.

        Args:
            venv_path: Path for the new venv.

        Raises:
            RuntimeError: If venv creation fails.
        """
        if venv_path.exists():
            shutil.rmtree(venv_path)

        result = subprocess.run(
            [str(self.get_production_python()), "-m", "venv", str(venv_path)],
            capture_output=True,
            text=True,
            timeout=120
        )

        if result.returncode != 0:
            raise RuntimeError(f"Failed to create venv: {result.stderr}")

        # Upgrade pip in the new venv
        pip_path = venv_path / "bin" / "pip"
        subprocess.run(
            [str(pip_path), "install", "--upgrade", "pip"],
            capture_output=True,
            timeout=60
        )

    # PyTorch package index for CUDA support
    PYTORCH_INDEX_URL = "https://download.pytorch.org/whl/cu128"

    def _install_requirements(self, venv_path: Path, requirements_file: Path) -> None:
        """Install requirements into a venv.

        Handles unavailable versions by relaxing constraints and retrying.
        Uses PyTorch index for CUDA support.

        Args:
            venv_path: Path to venv.
            requirements_file: Path to requirements file.

        Raises:
            RuntimeError: If installation fails after retries.
        """
        pip_path = venv_path / "bin" / "pip"

        # Use PyTorch index for CUDA packages
        result = subprocess.run(
            [
                str(pip_path), "install",
                "-r", str(requirements_file),
                "--extra-index-url", self.PYTORCH_INDEX_URL,
            ],
            capture_output=True,
            text=True,
            timeout=1800  # 30 minutes for large installs
        )

        if result.returncode != 0:
            # Check if it's a version not found error
            if "Could not find a version that satisfies" in result.stderr:
                logger.warning("Some package versions not available, retrying with relaxed constraints")
                self.console.print(
                    "[yellow]Some package versions not available on PyPI, relaxing constraints...[/yellow]"
                )

                # Create relaxed requirements file
                relaxed_path = self._create_relaxed_requirements(requirements_file, result.stderr)

                # Retry with relaxed requirements
                result = subprocess.run(
                    [
                        str(pip_path), "install",
                        "-r", str(relaxed_path),
                        "--extra-index-url", self.PYTORCH_INDEX_URL,
                    ],
                    capture_output=True,
                    text=True,
                    timeout=1800
                )

                if result.returncode != 0:
                    logger.error(f"pip install failed even with relaxed constraints: {result.stderr}")
                    raise RuntimeError(f"Failed to install requirements: {result.stderr[:500]}")

                self.console.print("[green]\u2713[/green] Installed with relaxed constraints")
                return

            logger.error(f"pip install failed: {result.stderr}")
            raise RuntimeError(f"Failed to install requirements: {result.stderr[:500]}")

    def _create_relaxed_requirements(self, original_path: Path, error_output: str) -> Path:
        """Create a requirements file with relaxed version constraints.

        Extracts packages that failed to install and removes their version pinning.

        Args:
            original_path: Path to original requirements file.
            error_output: pip stderr containing the error message.

        Returns:
            Path to relaxed requirements file.
        """
        import re

        # Extract package names that failed
        # Pattern: "Could not find a version that satisfies the requirement package==version"
        failed_packages = set()
        pattern = r"requirement (\S+)==[\d\.]+"
        matches = re.findall(pattern, error_output)
        for match in matches:
            failed_packages.add(match.lower())

        # Read original and relax failed packages
        original_content = original_path.read_text()
        relaxed_lines = []

        for line in original_content.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue

            # Check if this package failed
            package_name = line.split("==")[0].split(">=")[0].split("<=")[0].strip().lower()
            if package_name in failed_packages:
                # Remove version constraint entirely
                relaxed_lines.append(package_name)
                logger.info(f"Relaxed constraint for: {package_name}")
            else:
                relaxed_lines.append(line)

        # Write relaxed requirements
        relaxed_path = original_path.parent / f"{original_path.stem}-relaxed.txt"
        relaxed_path.write_text("\n".join(relaxed_lines) + "\n")

        return relaxed_path

    def _upgrade_component(
        self,
        venv_path: Path,
        upgrade_spec: str,
        related_upgrades: Optional[List[str]] = None
    ) -> None:
        """Upgrade a specific component in the venv.

        Args:
            venv_path: Path to venv.
            upgrade_spec: pip upgrade specification (e.g., "pyannote.audio>=4.0.0")
            related_upgrades: Optional list of additional packages to install
                             (e.g., git forks that support the upgrade)

        Raises:
            RuntimeError: If upgrade fails.
        """
        pip_path = venv_path / "bin" / "pip"

        # Step 1: Upgrade the main component
        self.console.print(f"  [dim]Installing {upgrade_spec}...[/dim]")
        result = subprocess.run(
            [str(pip_path), "install", "--upgrade", upgrade_spec],
            capture_output=True,
            text=True,
            timeout=600  # 10 minutes
        )

        if result.returncode != 0:
            logger.error(f"pip upgrade failed: {result.stderr}")
            raise RuntimeError(f"Failed to upgrade {upgrade_spec}: {result.stderr[:500]}")

        # Step 2: Install related upgrades (e.g., WhisperX fork for pyannote 4.0)
        if related_upgrades:
            for related_spec in related_upgrades:
                self.console.print(f"  [dim]Installing related: {related_spec[:60]}...[/dim]")

                # For git URLs, use --force-reinstall because the fork may have
                # the same version number as the installed package
                install_args = [str(pip_path), "install", "--upgrade"]
                if related_spec.startswith("git+"):
                    install_args.append("--force-reinstall")
                    self.console.print(f"    [dim](force-reinstall for git package)[/dim]")
                install_args.append(related_spec)

                result = subprocess.run(
                    install_args,
                    capture_output=True,
                    text=True,
                    timeout=600
                )

                if result.returncode != 0:
                    # Log error and raise - related packages are required for upgrade testing
                    logger.error(f"Failed to install related package: {related_spec}")
                    logger.error(f"Error: {result.stderr[:500]}")
                    self.console.print(
                        f"  [red]✗ Error:[/red] Failed to install {related_spec[:50]}"
                    )
                    self.console.print(f"    [dim]{result.stderr[:300]}[/dim]")
                    raise RuntimeError(
                        f"Failed to install required related package: {related_spec}. "
                        f"Error: {result.stderr[:200]}"
                    )
                else:
                    self.console.print(f"  [green]✓[/green] Installed related package")

    def get_venv_python(self, venv_path: Path) -> Path:
        """Get path to Python interpreter in a venv.

        Args:
            venv_path: Path to virtual environment.

        Returns:
            Path to python executable.
        """
        return venv_path / "bin" / "python"

    def get_env_vars(self, venv_path: Path) -> Dict[str, str]:
        """Get environment variables for running in a venv.

        Includes LD_LIBRARY_PATH for CUDA libraries.

        Args:
            venv_path: Path to virtual environment.

        Returns:
            Dict of environment variables.
        """
        env = os.environ.copy()

        # Set up CUDA library path for GPU inference
        cuda_lib_path = (
            venv_path / "lib" / "python3.12" / "site-packages" / "nvidia" / "cudnn" / "lib"
        )

        existing_ld_path = env.get("LD_LIBRARY_PATH", "")
        if cuda_lib_path.exists():
            env["LD_LIBRARY_PATH"] = f"{cuda_lib_path}:{existing_ld_path}"

        # Set venv-specific variables
        env["VIRTUAL_ENV"] = str(venv_path)
        env["PATH"] = f"{venv_path / 'bin'}:{env['PATH']}"

        return env

    def cleanup_test_environment(self, venv_path: Path, keep_requirements: bool = True) -> None:
        """Remove test venv after benchmarking.

        Args:
            venv_path: Path to virtual environment to remove.
            keep_requirements: If True, keeps frozen requirements file.
        """
        if venv_path.exists():
            self.console.print(f"[dim]Cleaning up test environment: {venv_path.name}[/dim]")
            shutil.rmtree(venv_path)
            logger.info(f"Removed test environment: {venv_path}")

    def cleanup_all_test_environments(self) -> int:
        """Remove all test environments.

        Returns:
            Number of environments removed.
        """
        count = 0
        if self.test_envs_dir.exists():
            for item in self.test_envs_dir.iterdir():
                if item.is_dir():
                    shutil.rmtree(item)
                    count += 1

        if count > 0:
            self.console.print(f"[dim]Cleaned up {count} test environment(s)[/dim]")

        return count

    def list_test_environments(self) -> List[Path]:
        """List all existing test environments.

        Returns:
            List of paths to test environment directories.
        """
        if not self.test_envs_dir.exists():
            return []

        return [
            item for item in self.test_envs_dir.iterdir()
            if item.is_dir() and (item / "bin" / "python").exists()
        ]

    def get_component_info(self, component: str) -> Optional[Dict]:
        """Get information about an upgradeable component.

        Args:
            component: Component name (e.g., "pyannote")

        Returns:
            Component info dict or None if not found.
        """
        return UPGRADEABLE_COMPONENTS.get(component)

    @property
    def supported_components(self) -> List[str]:
        """Get list of components that can be upgraded."""
        return list(UPGRADEABLE_COMPONENTS.keys())
