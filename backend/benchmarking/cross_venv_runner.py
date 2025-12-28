"""
CrossVenvBenchmarkRunner - Execute benchmarks in different virtual environments.

Phase 14.5: Enables running benchmarks via subprocess in isolated venvs.

Key features:
- Run benchmarks in production or test venvs via subprocess
- Pass proper environment variables (LD_LIBRARY_PATH for CUDA)
- Capture and parse benchmark results from state files
- Support sequential execution (GPU memory constraints)
"""

import json
import logging
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

from backend.benchmarking.isolated_env_manager import (
    IsolatedEnvironmentManager,
    EnvironmentInfo,
    UPGRADEABLE_COMPONENTS,
)
from backend.benchmarking.state_manager import StateManager, BenchmarkState

logger = logging.getLogger(__name__)


@dataclass
class SubprocessBenchmarkResult:
    """Result from running a benchmark in a subprocess."""

    run_id: str
    venv_type: str  # "production" or "test"
    component: str
    component_version: str
    benchmark_type: str  # "transcription" or "diarization"
    success: bool
    state: Optional[BenchmarkState]
    duration_seconds: float
    stdout: str
    stderr: str
    error_message: Optional[str] = None


class CrossVenvBenchmarkRunner:
    """Execute benchmarks in different virtual environments."""

    BENCHMARK_SCRIPT = "backend/scripts/benchmark_models.py"

    def __init__(
        self,
        env_manager: Optional[IsolatedEnvironmentManager] = None,
        project_root: Optional[Path] = None
    ):
        """Initialize the cross-venv runner.

        Args:
            env_manager: Environment manager for creating/accessing venvs.
            project_root: Project root directory.
        """
        self.project_root = Path(project_root) if project_root else Path.cwd()
        self.env_manager = env_manager or IsolatedEnvironmentManager(
            project_root=self.project_root
        )
        self.state_manager = StateManager()
        self.console = Console()

    def _build_benchmark_command(
        self,
        python_path: Path,
        benchmark_type: str,
        samples: int,
        run_id: str,
        engines: Optional[List[str]] = None
    ) -> List[str]:
        """Build the benchmark command to execute.

        Args:
            python_path: Path to Python interpreter.
            benchmark_type: "transcription" or "diarization".
            samples: Number of samples to run.
            run_id: Unique run identifier.
            engines: Optional list of engine names to test.

        Returns:
            Command as list of strings.
        """
        script_path = self.project_root / self.BENCHMARK_SCRIPT

        cmd = [
            str(python_path),
            str(script_path),
            "--run",
            "--samples", str(samples),
            "--run-id", run_id,
        ]

        # Add engine filter based on benchmark type
        if benchmark_type == "diarization":
            # Only run diarization engines
            cmd.extend(["--engines", "production-diarization,pyannote-4.0"])
        elif benchmark_type == "transcription":
            # Only run transcription engines
            if engines:
                cmd.extend(["--engines", ",".join(engines)])
            else:
                cmd.extend(["--engines", "production,large-v3-turbo"])

        return cmd

    def run_in_venv(
        self,
        venv_path: Path,
        benchmark_type: str,
        samples: int,
        run_id: str,
        component: str,
        component_version: str,
        venv_type: str = "test",
        timeout: int = 3600  # 1 hour default
    ) -> SubprocessBenchmarkResult:
        """Run benchmark via subprocess in specified venv.

        Args:
            venv_path: Path to virtual environment.
            benchmark_type: "transcription" or "diarization".
            samples: Number of samples to benchmark.
            run_id: Unique run identifier.
            component: Component being tested (e.g., "pyannote").
            component_version: Version of component in this venv.
            venv_type: "production" or "test".
            timeout: Maximum time for benchmark in seconds.

        Returns:
            SubprocessBenchmarkResult with results or error info.
        """
        python_path = self.env_manager.get_venv_python(venv_path)
        env_vars = self.env_manager.get_env_vars(venv_path)

        cmd = self._build_benchmark_command(
            python_path=python_path,
            benchmark_type=benchmark_type,
            samples=samples,
            run_id=run_id
        )

        self.console.print(f"[dim]Running benchmark in {venv_type} environment...[/dim]")
        self.console.print(f"[dim]  Python: {python_path}[/dim]")
        self.console.print(f"[dim]  Component: {component} {component_version}[/dim]")

        start_time = time.time()

        try:
            result = subprocess.run(
                cmd,
                env=env_vars,
                cwd=str(self.project_root),
                capture_output=True,
                text=True,
                timeout=timeout
            )

            duration = time.time() - start_time

            # Try to load the state from the state manager
            state = self.state_manager.load_by_id(run_id)

            if result.returncode != 0:
                return SubprocessBenchmarkResult(
                    run_id=run_id,
                    venv_type=venv_type,
                    component=component,
                    component_version=component_version,
                    benchmark_type=benchmark_type,
                    success=False,
                    state=state,
                    duration_seconds=duration,
                    stdout=result.stdout,
                    stderr=result.stderr,
                    error_message=f"Benchmark failed with return code {result.returncode}"
                )

            return SubprocessBenchmarkResult(
                run_id=run_id,
                venv_type=venv_type,
                component=component,
                component_version=component_version,
                benchmark_type=benchmark_type,
                success=True,
                state=state,
                duration_seconds=duration,
                stdout=result.stdout,
                stderr=result.stderr
            )

        except subprocess.TimeoutExpired:
            duration = time.time() - start_time
            return SubprocessBenchmarkResult(
                run_id=run_id,
                venv_type=venv_type,
                component=component,
                component_version=component_version,
                benchmark_type=benchmark_type,
                success=False,
                state=None,
                duration_seconds=duration,
                stdout="",
                stderr="",
                error_message=f"Benchmark timed out after {timeout} seconds"
            )

        except Exception as e:
            duration = time.time() - start_time
            logger.exception(f"Benchmark subprocess failed: {e}")
            return SubprocessBenchmarkResult(
                run_id=run_id,
                venv_type=venv_type,
                component=component,
                component_version=component_version,
                benchmark_type=benchmark_type,
                success=False,
                state=None,
                duration_seconds=duration,
                stdout="",
                stderr=str(e),
                error_message=str(e)
            )

    def run_production_baseline(
        self,
        benchmark_type: str,
        samples: int,
        component: str
    ) -> SubprocessBenchmarkResult:
        """Run benchmark in production venv.

        Args:
            benchmark_type: "transcription" or "diarization".
            samples: Number of samples to benchmark.
            component: Component being tested (for labeling).

        Returns:
            SubprocessBenchmarkResult with production baseline results.
        """
        run_id = f"prod_{str(uuid.uuid4())[:8]}"
        production_venv = self.env_manager.production_venv

        # Get production version of component
        component_info = UPGRADEABLE_COMPONENTS.get(component, {})
        package_name = component_info.get("package", component)
        production_version = (
            self.env_manager.get_package_version(package_name, production_venv)
            or "unknown"
        )

        self.console.print("\n[bold cyan]Running BASELINE benchmark (production)...[/bold cyan]")

        return self.run_in_venv(
            venv_path=production_venv,
            benchmark_type=benchmark_type,
            samples=samples,
            run_id=run_id,
            component=component,
            component_version=production_version,
            venv_type="production"
        )

    def run_candidate_test(
        self,
        test_env: EnvironmentInfo,
        benchmark_type: str,
        samples: int
    ) -> SubprocessBenchmarkResult:
        """Run benchmark in test venv.

        Args:
            test_env: Environment info for test venv.
            benchmark_type: "transcription" or "diarization".
            samples: Number of samples to benchmark.

        Returns:
            SubprocessBenchmarkResult with candidate test results.
        """
        run_id = f"test_{str(uuid.uuid4())[:8]}"

        self.console.print("\n[bold cyan]Running CANDIDATE benchmark (test environment)...[/bold cyan]")

        return self.run_in_venv(
            venv_path=test_env.venv_path,
            benchmark_type=benchmark_type,
            samples=samples,
            run_id=run_id,
            component=test_env.component,
            component_version=test_env.installed_version or test_env.target_version,
            venv_type="test"
        )

    def run_comparison_benchmark(
        self,
        component: str,
        samples: int,
        target_version: Optional[str] = None,
        preserve_test_env: bool = False
    ) -> tuple[SubprocessBenchmarkResult, SubprocessBenchmarkResult, Optional[EnvironmentInfo]]:
        """Run full comparison: production baseline vs test candidate.

        This is the main entry point for testing upgrades.

        Args:
            component: Component to test (e.g., "pyannote").
            samples: Number of samples to benchmark.
            target_version: Specific version to test, or None for latest.
            preserve_test_env: Keep test environment after benchmarking.

        Returns:
            Tuple of (baseline_result, candidate_result, test_env_info).
        """
        # Determine benchmark type from component
        component_info = UPGRADEABLE_COMPONENTS.get(component)
        if not component_info:
            raise ValueError(f"Unknown component: {component}")

        benchmark_type = component_info["benchmark_type"]

        self.console.print(f"\n[bold]Testing {component} upgrade[/bold]")
        self.console.print(f"  Benchmark type: {benchmark_type}")
        self.console.print(f"  Samples: {samples}")

        # Step 1: Create test environment
        test_env = self.env_manager.create_test_environment(
            component=component,
            target_version=target_version
        )

        try:
            # Step 2: Run baseline benchmark (production)
            baseline_result = self.run_production_baseline(
                benchmark_type=benchmark_type,
                samples=samples,
                component=component
            )

            if not baseline_result.success:
                self.console.print(
                    f"[red]Baseline benchmark failed: {baseline_result.error_message}[/red]"
                )
                # Still continue to test candidate for debugging

            # Step 3: Run candidate benchmark (test environment)
            candidate_result = self.run_candidate_test(
                test_env=test_env,
                benchmark_type=benchmark_type,
                samples=samples
            )

            if not candidate_result.success:
                self.console.print(
                    f"[red]Candidate benchmark failed: {candidate_result.error_message}[/red]"
                )

            return baseline_result, candidate_result, test_env

        finally:
            # Cleanup test environment if not preserving
            if not preserve_test_env:
                self.env_manager.cleanup_test_environment(test_env.venv_path)

    def display_subprocess_output(
        self,
        result: SubprocessBenchmarkResult,
        show_full: bool = False
    ) -> None:
        """Display output from a subprocess benchmark run.

        Args:
            result: Subprocess benchmark result.
            show_full: If True, show full stdout/stderr.
        """
        status = "[green]✓ Success[/green]" if result.success else "[red]✗ Failed[/red]"

        self.console.print(f"\n{result.venv_type.upper()} Benchmark: {status}")
        self.console.print(f"  Duration: {result.duration_seconds:.1f}s")
        self.console.print(f"  Component: {result.component} {result.component_version}")
        self.console.print(f"  Benchmark type: {result.benchmark_type}")
        self.console.print(f"  Run ID: {result.run_id}")

        if result.error_message:
            self.console.print(f"  [red]Error: {result.error_message}[/red]")

        # Always show state information for debugging
        if result.state:
            self.console.print(f"  [cyan]State captured:[/cyan]")
            self.console.print(f"    Completed samples: {result.state.completed_samples}/{result.state.total_samples}")
            self.console.print(f"    Engines configured: {result.state.engines_to_test}")

            # Show transcription results summary
            if result.state.transcription_results:
                trans_summary = {
                    engine: len(samples)
                    for engine, samples in result.state.transcription_results.items()
                }
                self.console.print(f"    Transcription samples: {trans_summary}")
            else:
                self.console.print(f"    Transcription samples: [dim]none[/dim]")

            # Show diarization results summary
            if result.state.diarization_results:
                diar_summary = {
                    engine: len(samples)
                    for engine, samples in result.state.diarization_results.items()
                }
                self.console.print(f"    Diarization samples: {diar_summary}")
            else:
                self.console.print(f"    Diarization samples: [dim]none[/dim]")
        else:
            self.console.print(f"  [yellow]⚠ No state captured![/yellow]")
            self.console.print(f"    This may indicate the benchmark subprocess failed early")
            self.console.print(f"    or the state file was not written/found.")

        # Check for errors in stderr
        if result.stderr:
            error_indicators = ["Error", "Exception", "Traceback", "FAILED", "ModuleNotFoundError"]
            has_errors = any(indicator in result.stderr for indicator in error_indicators)
            if has_errors:
                self.console.print(f"  [red]⚠ Errors detected in stderr![/red]")

        if show_full or not result.success:
            if result.stderr:
                self.console.print("\n[dim]STDERR (last 30 lines):[/dim]")
                stderr_lines = result.stderr.strip().split("\n")
                for line in stderr_lines[-30:]:
                    # Highlight error lines
                    if any(err in line for err in ["Error", "Exception", "Traceback"]):
                        self.console.print(f"  [red]{line}[/red]")
                    else:
                        self.console.print(f"  [dim]{line}[/dim]")

            if result.stdout and not result.success:
                self.console.print("\n[dim]STDOUT (last 20 lines):[/dim]")
                stdout_lines = result.stdout.strip().split("\n")
                for line in stdout_lines[-20:]:
                    self.console.print(f"  [dim]{line}[/dim]")
