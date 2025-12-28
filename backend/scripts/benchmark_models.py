#!/usr/bin/env python3
"""
Model Benchmarking CLI - Phase 14

Main entry point for benchmarking transcription and diarization models.

Usage:
    python scripts/benchmark_models.py --check-updates
    python scripts/benchmark_models.py --run
    python scripts/benchmark_models.py --resume
    python scripts/benchmark_models.py --run --quick
    python scripts/benchmark_models.py --show-results
    python scripts/benchmark_models.py --clean

Week 4 Task 4.3: CLI Entry Point
"""

import argparse
import sys
import time
import uuid
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, List

# Add project root to path for imports
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment before any other imports
from dotenv import load_dotenv
load_dotenv(project_root / "backend" / ".env")

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box

# Import benchmarking modules
from backend.benchmarking import (
    ModelDetector,
    CorpusManager,
    StateManager,
    TranscriptionBenchmark,
    DiarizationBenchmark,
    GenAIEvaluator,
)
from backend.benchmarking.engines import (
    ProductionTranscriptionEngine,
    ProductionDiarizationEngine,
    WhisperV3Engine,
    WhisperV3TurboEngine,
    WhisperDistilEngine,
    Pyannote4Engine,
)
from backend.benchmarking.results_reporter import (
    ResultsReporter,
    BenchmarkReport,
)
from backend.benchmarking.migrator import (
    SimpleMigrator,
    ProductionMigrator,
    ComplexMigrationReporter,
    MigrationStatus,
)
from backend.benchmarking.isolated_env_manager import (
    IsolatedEnvironmentManager,
    UPGRADEABLE_COMPONENTS,
)
from backend.benchmarking.cross_venv_runner import CrossVenvBenchmarkRunner
from backend.benchmarking.benchmark_comparator import BenchmarkComparator
from backend.config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

console = Console()


def check_updates() -> None:
    """Check for available model updates."""
    console.print("\n[bold blue]Checking for model updates...[/bold blue]\n")

    detector = ModelDetector()

    # Show current versions first
    current = detector.get_current_versions()
    console.print("[cyan]Current Versions:[/cyan]")
    console.print(f"  Whisper Model: {current['whisper_model']}")
    console.print(f"  WhisperX: {current['whisperx_version']}")
    console.print(f"  Pyannote: {current['pyannote_version']}")
    console.print()

    # Check transcription models
    console.print("[cyan]Transcription Models:[/cyan]")
    trans_updates = detector.check_transcription_models()
    if trans_updates:
        table = Table(box=box.ROUNDED)
        table.add_column("Model", style="white")
        table.add_column("Current", style="dim")
        table.add_column("Available", style="green")
        table.add_column("Migration", style="yellow")

        for upgrade in trans_updates:
            migration_str = "SIMPLE" if upgrade.migration_type.value == "config_only" else "COMPLEX"
            table.add_row(
                upgrade.model_name,
                upgrade.current_version,
                upgrade.available_version,
                migration_str,
            )
        console.print(table)
    else:
        console.print("  [dim]No transcription model updates available.[/dim]")

    console.print()

    # Check diarization models
    console.print("[cyan]Diarization Models:[/cyan]")
    diar_updates = detector.check_diarization_models()
    if diar_updates:
        table = Table(box=box.ROUNDED)
        table.add_column("Model", style="white")
        table.add_column("Current", style="dim")
        table.add_column("Available", style="green")
        table.add_column("Migration", style="yellow")

        for upgrade in diar_updates:
            migration_str = "SIMPLE" if upgrade.migration_type.value == "config_only" else "COMPLEX"
            table.add_row(
                upgrade.model_name,
                upgrade.current_version,
                upgrade.available_version,
                migration_str,
            )
        console.print(table)
    else:
        console.print("  [dim]No diarization model updates available.[/dim]")

    console.print()


def run_benchmark(
    quick: bool = False,
    extended: bool = False,
    sample_count: Optional[int] = None,
    engines_filter: Optional[List[str]] = None,
    evaluator_model: Optional[str] = None,
    output_path: Optional[str] = None,
    run_id: Optional[str] = None,
) -> None:
    """Run full benchmark suite."""
    # Use provided run_id or generate a new one
    run_id = run_id or str(uuid.uuid4())[:8]
    start_time = time.time()

    console.print()
    console.print(
        Panel(
            f"[bold blue]Starting Model Benchmark[/bold blue]\n\n"
            f"Run ID: {run_id}\n"
            f"Mode: {'Quick' if quick else 'Extended' if extended else 'Standard'}\n"
            f"Evaluator: {evaluator_model or 'gpt-4o'}",
            title="[bold]BENCHMARK INITIALIZATION[/bold]",
            border_style="blue"
        )
    )
    console.print()

    # Initialize components
    state_manager = StateManager()
    genai_evaluator = GenAIEvaluator(model=evaluator_model)
    corpus_manager = CorpusManager()
    reporter = ResultsReporter(output_dir="benchmarking/results")

    # Determine sample count
    if quick:
        target_samples = 3
    elif extended:
        target_samples = None  # All samples
    elif sample_count:
        target_samples = sample_count
    else:
        target_samples = 10  # Default

    # Get benchmark samples
    console.print("[cyan]Loading benchmark samples...[/cyan]")
    # Use select_diverse_conversations for existing data with ground truth
    samples = corpus_manager.select_diverse_conversations(
        num_samples=target_samples if target_samples else 10,
        require_named_speakers=False  # Don't require named speakers for broader coverage
    )
    if not samples:
        console.print("[red]No samples available for benchmarking.[/red]")
        console.print("[dim]Ensure database has conversations with audio files.[/dim]")
        return

    console.print(f"  Loaded {len(samples)} samples\n")

    # Initialize transcription engines
    console.print("[cyan]Initializing transcription engines...[/cyan]")
    trans_engines = []

    if not engines_filter or "production" in engines_filter:
        trans_engines.append(ProductionTranscriptionEngine())
    if not engines_filter or "large-v3" in engines_filter:
        trans_engines.append(WhisperV3Engine())
    if not engines_filter or "large-v3-turbo" in engines_filter:
        trans_engines.append(WhisperV3TurboEngine())
    if not engines_filter or "distil-large-v3" in engines_filter:
        trans_engines.append(WhisperDistilEngine())

    console.print(f"  {len(trans_engines)} transcription engines configured\n")

    # Initialize diarization engines
    console.print("[cyan]Initializing diarization engines...[/cyan]")
    diar_engines = []

    if not engines_filter or "production-diarization" in engines_filter:
        diar_engines.append(ProductionDiarizationEngine())
    if not engines_filter or "pyannote-4.0" in engines_filter:
        diar_engines.append(Pyannote4Engine())

    console.print(f"  {len(diar_engines)} diarization engines configured\n")

    # Initialize state manager for this run
    all_engine_names = [e.name for e in trans_engines] + [e.name for e in diar_engines]
    sample_ids = [s.id for s in samples]
    state_manager.initialize_run(
        run_id=run_id,
        total_samples=len(samples) * len(trans_engines),  # Per engine per sample
        engines=all_engine_names,
        sample_ids=sample_ids,
        evaluator_model=evaluator_model or "gpt-4o",
    )

    # Run transcription benchmarks
    console.print("[bold cyan]═══ TRANSCRIPTION BENCHMARK ═══[/bold cyan]\n")

    trans_benchmark = TranscriptionBenchmark(
        state_manager=state_manager,
        genai_evaluator=genai_evaluator,
    )

    trans_results = trans_benchmark.run_all_benchmarks(
        engines=trans_engines,
        samples=samples,
        unload_after_each=True,
    )

    trans_aggregated = trans_benchmark.aggregate_results(trans_results)
    console.print(trans_benchmark.format_comparison_table(trans_aggregated))
    console.print()

    # Prepare transcript segments for diarization
    transcript_segments = {}
    for engine_name, results in trans_results.items():
        if "production" in engine_name.lower():
            for result in results:
                # Use production transcription for diarization alignment
                if result.sample_id not in transcript_segments:
                    transcript_segments[result.sample_id] = []
                # We'd need the actual segments here, not just the transcript
                # For now, use empty list as placeholder
                transcript_segments[result.sample_id] = []

    # Run diarization benchmarks
    console.print("[bold cyan]═══ DIARIZATION BENCHMARK ═══[/bold cyan]\n")

    diar_benchmark = DiarizationBenchmark(
        state_manager=state_manager,
        genai_evaluator=genai_evaluator,
    )

    diar_results = diar_benchmark.run_all_benchmarks(
        engines=diar_engines,
        samples=samples,
        transcript_results=transcript_segments,
        unload_after_each=True,
    )

    diar_aggregated = diar_benchmark.aggregate_results(diar_results)
    console.print(diar_benchmark.format_comparison_table(diar_aggregated))
    console.print()

    # Display final results
    elapsed_time = time.time() - start_time
    reporter.display_results(trans_aggregated, diar_aggregated)

    # Generate and export report
    report = BenchmarkReport(
        run_id=run_id,
        completed_at=datetime.now().isoformat(),
        transcription_results=trans_aggregated,
        diarization_results=diar_aggregated,
        total_samples=len(samples),
        total_duration_seconds=elapsed_time,
    )

    output_file = reporter.export_json(report, output_path)

    # Prompt for migrations
    recommendations = reporter.generate_recommendations(trans_aggregated, diar_aggregated)

    # Handle transcription migration
    trans_rec = recommendations.get("transcription", {})
    if trans_rec.get("should_migrate") and trans_rec.get("migration_type") == "config_only":
        if reporter.prompt_migration(trans_rec):
            migrator = SimpleMigrator()
            result = migrator.migrate({
                "config_key": "WHISPER_MODEL_SIZE",
                "new_value": trans_rec.get("recommended_model", "").replace("whisper-", ""),
            })
            if result.status == MigrationStatus.SUCCESS:
                reporter.display_migration_success({
                    "backup_path": result.backup_path,
                    "changes_made": result.changes_made,
                })
            else:
                reporter.display_migration_failure(result.message, result.backup_path)

    # Handle diarization migration (complex - just display info)
    diar_rec = recommendations.get("diarization", {})
    if diar_rec.get("should_migrate"):
        complex_reporter = ComplexMigrationReporter()
        complex_reporter.display_summary({
            "model_type": "Pyannote Diarization",
            "current_version": "3.4.0",
            "target_version": "4.0.0",
        })

    console.print(f"\n[dim]Benchmark completed in {elapsed_time:.1f} seconds[/dim]")
    console.print(f"[dim]Results saved to: {output_file}[/dim]\n")


def resume_benchmark() -> None:
    """Resume an interrupted benchmark."""
    console.print("\n[bold blue]Checking for interrupted benchmarks...[/bold blue]\n")

    state_manager = StateManager()
    state = state_manager.load_latest()

    if not state:
        console.print("[dim]No interrupted benchmarks found.[/dim]\n")
        return

    console.print(
        Panel(
            f"[bold]Found incomplete benchmark[/bold]\n\n"
            f"Run ID: {state.run_id}\n"
            f"Started: {state.started_at}\n"
            f"Progress: {state.completed_samples}/{state.total_samples} samples\n"
            f"Last engine: {state.current_engine or 'N/A'}",
            title="[bold yellow]RESUME AVAILABLE[/bold yellow]",
            border_style="yellow"
        )
    )

    response = console.input("\n[bold]Resume this benchmark?[/bold] [Y/n]: ")
    if response.lower().strip() in ("", "y", "yes"):
        console.print("\n[green]Resuming benchmark...[/green]\n")
        # TODO: Implement actual resume logic using saved state
        console.print("[dim]Resume functionality will use saved state.[/dim]")
    else:
        console.print("[dim]Resume cancelled.[/dim]")


def show_results(output_path: Optional[str] = None) -> None:
    """Display results from last benchmark run."""
    import json
    from pathlib import Path

    results_dir = Path("benchmarking/results")

    if output_path:
        results_file = Path(output_path)
    else:
        # Find most recent results file
        if not results_dir.exists():
            console.print("[dim]No benchmark results found.[/dim]")
            return

        results_files = sorted(results_dir.glob("benchmark_results_*.json"), reverse=True)
        if not results_files:
            console.print("[dim]No benchmark results found.[/dim]")
            return

        results_file = results_files[0]

    console.print(f"\n[cyan]Loading results from:[/cyan] {results_file}\n")

    with open(results_file) as f:
        report = json.load(f)

    reporter = ResultsReporter()
    reporter.display_results(
        report.get("transcription_results", {}),
        report.get("diarization_results", {}),
    )


def test_upgrade(
    component: str,
    samples: int = 3,
    target_version: Optional[str] = None,
    preserve_test_env: bool = False,
) -> None:
    """Test component upgrade in isolated environment.

    This is the main entry point for Phase 14.5 isolated upgrade testing.

    Args:
        component: Component to test (e.g., "pyannote", "whisperx").
        samples: Number of samples to benchmark.
        target_version: Specific version to test, or None for latest.
        preserve_test_env: Keep test environment after benchmarking.
    """
    # Validate component
    if component not in UPGRADEABLE_COMPONENTS:
        valid = ", ".join(UPGRADEABLE_COMPONENTS.keys())
        console.print(f"[red]Unknown component: {component}[/red]")
        console.print(f"[dim]Valid components: {valid}[/dim]")
        return

    component_info = UPGRADEABLE_COMPONENTS[component]

    console.print()
    console.print(
        Panel(
            f"[bold blue]Upgrade Test: {component}[/bold blue]\n\n"
            f"[bold]Package:[/bold] {component_info['package']}\n"
            f"[bold]Target:[/bold] {target_version or 'latest'}\n"
            f"[bold]Benchmark:[/bold] {component_info['benchmark_type']}\n"
            f"[bold]Samples:[/bold] {samples}",
            title="[bold]ISOLATED UPGRADE TEST[/bold]",
            border_style="blue"
        )
    )

    # Confirm with user
    response = console.input(
        "\n[bold]This will create an isolated test environment. Continue?[/bold] [Y/n]: "
    )
    if response.lower().strip() not in ("", "y", "yes"):
        console.print("[dim]Upgrade test cancelled.[/dim]")
        return

    console.print()

    # Initialize components
    env_manager = IsolatedEnvironmentManager()
    runner = CrossVenvBenchmarkRunner(env_manager=env_manager)
    comparator = BenchmarkComparator()

    try:
        # Run comparison benchmark
        baseline_result, candidate_result, test_env = runner.run_comparison_benchmark(
            component=component,
            samples=samples,
            target_version=target_version,
            preserve_test_env=preserve_test_env
        )

        # Display subprocess outputs for debugging
        runner.display_subprocess_output(baseline_result)
        runner.display_subprocess_output(candidate_result)

        # Compare results
        comparison = comparator.compare(baseline_result, candidate_result)

        # Display comparison
        comparator.display_comparison(comparison)

        # Offer migration if candidate wins
        if comparison.winner == "candidate" and comparison.confidence in ("high", "medium"):
            response = console.input(
                "\n[bold yellow]Would you like to upgrade production?[/bold yellow] [y/N]: "
            )
            if response.lower().strip() in ("y", "yes"):
                migrator = ProductionMigrator()
                result = migrator.migrate_component(
                    component=component_info["package"],
                    target_version=comparison.candidate_version,
                    comparison_result={
                        "winner": comparison.winner,
                        "confidence": comparison.confidence,
                        "metrics": [m.name for m in comparison.metrics],
                    }
                )
                if result.status == MigrationStatus.SUCCESS:
                    console.print(f"[green]\u2713 {result.message}[/green]")
                    if result.changes_made:
                        for change in result.changes_made:
                            console.print(f"  [dim]{change}[/dim]")
                else:
                    console.print(f"[red]\u2717 Migration failed: {result.message}[/red]")
                    if result.backup_path:
                        console.print(f"  [dim]Backup available: {result.backup_path}[/dim]")
            else:
                console.print("[dim]Migration skipped.[/dim]")

        # Log results
        _log_upgrade_test(component, comparison, baseline_result, candidate_result)

    except Exception as e:
        console.print(f"[red]Upgrade test failed: {e}[/red]")
        logger.exception("Upgrade test failed")
        raise


def _log_upgrade_test(
    component: str,
    comparison,
    baseline_result,
    candidate_result
) -> None:
    """Log upgrade test results to file with full debugging information.

    Args:
        component: Component tested.
        comparison: ComparisonResult.
        baseline_result: Baseline benchmark result.
        candidate_result: Candidate benchmark result.
    """
    import json
    from datetime import datetime

    logs_dir = Path("benchmarking/logs")
    logs_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = logs_dir / f"upgrade_test_{component}_{timestamp}.json"

    def extract_state_info(state) -> dict:
        """Extract relevant state information for logging."""
        if state is None:
            return {"error": "No state captured"}
        return {
            "run_id": state.run_id,
            "completed_samples": state.completed_samples,
            "total_samples": state.total_samples,
            "engines_to_test": state.engines_to_test,
            "sample_ids": state.sample_ids,
            "transcription_results_count": len(state.transcription_results),
            "diarization_results_count": len(state.diarization_results),
            "transcription_engines": list(state.transcription_results.keys()),
            "diarization_engines": list(state.diarization_results.keys()),
            # Include sample counts per engine
            "transcription_samples_per_engine": {
                engine: len(samples)
                for engine, samples in state.transcription_results.items()
            },
            "diarization_samples_per_engine": {
                engine: len(samples)
                for engine, samples in state.diarization_results.items()
            },
        }

    def extract_subprocess_info(result) -> dict:
        """Extract subprocess execution information."""
        info = {
            "run_id": result.run_id,
            "venv_type": result.venv_type,
            "component": result.component,
            "component_version": result.component_version,
            "benchmark_type": result.benchmark_type,
            "success": result.success,
            "duration_seconds": result.duration_seconds,
            "error_message": result.error_message,
            "state": extract_state_info(result.state),
        }
        # Capture last 100 lines of stdout/stderr for debugging
        if result.stdout:
            stdout_lines = result.stdout.strip().split("\n")
            info["stdout_lines"] = len(stdout_lines)
            info["stdout_last_100"] = stdout_lines[-100:] if len(stdout_lines) > 100 else stdout_lines
        else:
            info["stdout_lines"] = 0
            info["stdout_last_100"] = []

        if result.stderr:
            stderr_lines = result.stderr.strip().split("\n")
            info["stderr_lines"] = len(stderr_lines)
            info["stderr_last_100"] = stderr_lines[-100:] if len(stderr_lines) > 100 else stderr_lines
            # Check for Python errors/exceptions
            error_indicators = ["Error", "Exception", "Traceback", "FAILED"]
            info["stderr_has_errors"] = any(
                indicator in result.stderr for indicator in error_indicators
            )
        else:
            info["stderr_lines"] = 0
            info["stderr_last_100"] = []
            info["stderr_has_errors"] = False

        return info

    log_data = {
        "timestamp": datetime.now().isoformat(),
        "component": component,
        "baseline_version": comparison.baseline_version,
        "candidate_version": comparison.candidate_version,
        "samples_compared": comparison.samples_compared,
        "winner": comparison.winner,
        "confidence": comparison.confidence,
        "recommendation": comparison.recommendation,
        "metrics": [
            {
                "name": m.name,
                "baseline": m.baseline_value,
                "candidate": m.candidate_value,
                "improvement_pct": m.improvement_pct,
                "winner": m.winner
            }
            for m in comparison.metrics
        ],
        # Detailed subprocess information
        "baseline": extract_subprocess_info(baseline_result),
        "candidate": extract_subprocess_info(candidate_result),
        # Quick summary flags for debugging
        "debug_flags": {
            "baseline_has_state": baseline_result.state is not None,
            "candidate_has_state": candidate_result.state is not None,
            "baseline_completed_samples": (
                baseline_result.state.completed_samples
                if baseline_result.state else 0
            ),
            "candidate_completed_samples": (
                candidate_result.state.completed_samples
                if candidate_result.state else 0
            ),
            "states_have_diarization_results": (
                bool(baseline_result.state and baseline_result.state.diarization_results) and
                bool(candidate_result.state and candidate_result.state.diarization_results)
            ),
        },
    }

    with open(log_file, "w") as f:
        json.dump(log_data, f, indent=2)

    console.print(f"\n[dim]Results logged to: {log_file}[/dim]")

    # Print quick diagnostic summary
    if log_data["debug_flags"]["baseline_completed_samples"] == 0:
        console.print("[yellow]⚠ Warning: Baseline completed 0 samples[/yellow]")
    if log_data["debug_flags"]["candidate_completed_samples"] == 0:
        console.print("[yellow]⚠ Warning: Candidate completed 0 samples[/yellow]")
    if not log_data["debug_flags"]["states_have_diarization_results"]:
        console.print("[yellow]⚠ Warning: Missing diarization results in state[/yellow]")


def list_components() -> None:
    """List available components for upgrade testing."""
    console.print("\n[bold blue]Available Components for Upgrade Testing[/bold blue]\n")

    env_manager = IsolatedEnvironmentManager()

    table = Table(box=box.ROUNDED)
    table.add_column("Component", style="cyan")
    table.add_column("Package", style="white")
    table.add_column("Current Version", style="dim")
    table.add_column("Benchmark Type", style="yellow")

    for name, info in UPGRADEABLE_COMPONENTS.items():
        current_version = env_manager.get_package_version(info["package"]) or "not installed"
        table.add_row(
            name,
            info["package"],
            current_version,
            info["benchmark_type"]
        )

    console.print(table)
    console.print("\n[dim]Use: ./benchmark --test-upgrade <component> --samples N[/dim]\n")


def clean_state() -> None:
    """Clean up benchmark state files."""
    import shutil

    state_dir = Path("benchmarking/state")
    results_dir = Path("benchmarking/results")
    backups_dir = Path("benchmarking/backups")

    console.print("\n[bold yellow]Cleanup Options:[/bold yellow]\n")
    console.print("  1. State files (interrupted benchmark data)")
    console.print("  2. Results files (benchmark results JSON)")
    console.print("  3. Backup files (.env backups)")
    console.print("  4. All of the above")
    console.print("  5. Cancel")

    response = console.input("\n[bold]Select option[/bold] [1-5]: ")

    if response == "5" or not response:
        console.print("[dim]Cleanup cancelled.[/dim]")
        return

    cleaned = []

    if response in ("1", "4") and state_dir.exists():
        shutil.rmtree(state_dir, ignore_errors=True)
        state_dir.mkdir(parents=True, exist_ok=True)
        cleaned.append("state files")

    if response in ("2", "4") and results_dir.exists():
        shutil.rmtree(results_dir, ignore_errors=True)
        results_dir.mkdir(parents=True, exist_ok=True)
        cleaned.append("results files")

    if response in ("3", "4") and backups_dir.exists():
        shutil.rmtree(backups_dir, ignore_errors=True)
        backups_dir.mkdir(parents=True, exist_ok=True)
        cleaned.append("backup files")

    if cleaned:
        console.print(f"\n[green]Cleaned:[/green] {', '.join(cleaned)}")
    else:
        console.print("[dim]Nothing to clean.[/dim]")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Model Benchmarking CLI - Phase 14",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/benchmark_models.py --check-updates
  python scripts/benchmark_models.py --run
  python scripts/benchmark_models.py --run --quick
  python scripts/benchmark_models.py --run --samples 15
  python scripts/benchmark_models.py --resume
  python scripts/benchmark_models.py --show-results
  python scripts/benchmark_models.py --clean
        """
    )

    # Mode arguments (mutually exclusive)
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument(
        "--check-updates",
        action="store_true",
        help="Check for available model updates"
    )
    mode_group.add_argument(
        "--run",
        action="store_true",
        help="Run benchmark suite"
    )
    mode_group.add_argument(
        "--resume",
        action="store_true",
        help="Resume interrupted benchmark"
    )
    mode_group.add_argument(
        "--show-results",
        action="store_true",
        help="Display results from last benchmark"
    )
    mode_group.add_argument(
        "--clean",
        action="store_true",
        help="Clean up benchmark state files"
    )
    mode_group.add_argument(
        "--test-upgrade",
        metavar="COMPONENT",
        type=str,
        help="Test upgrade of component in isolated environment (pyannote, whisperx, faster-whisper)"
    )
    mode_group.add_argument(
        "--list-components",
        action="store_true",
        help="List available components for upgrade testing"
    )

    # Run options
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Quick validation run (3-5 samples)"
    )
    parser.add_argument(
        "--extended",
        action="store_true",
        help="Extended benchmark (all samples)"
    )
    parser.add_argument(
        "--samples",
        type=int,
        help="Number of samples to use"
    )
    parser.add_argument(
        "--engines",
        type=str,
        help="Comma-separated list of engines to test"
    )
    parser.add_argument(
        "--evaluator-model",
        type=str,
        default=None,
        help="GenAI evaluator model (default: gpt-4o)"
    )
    parser.add_argument(
        "--output",
        type=str,
        help="Output path for results JSON"
    )
    parser.add_argument(
        "--target-version",
        type=str,
        help="Specific version to test (for --test-upgrade)"
    )
    parser.add_argument(
        "--preserve-test-env",
        action="store_true",
        help="Keep test environment after benchmarking (for debugging)"
    )
    parser.add_argument(
        "--run-id",
        type=str,
        help="Unique run identifier (for subprocess coordination)"
    )

    args = parser.parse_args()

    try:
        if args.check_updates:
            check_updates()
        elif args.run:
            engines_filter = args.engines.split(",") if args.engines else None
            run_benchmark(
                quick=args.quick,
                extended=args.extended,
                sample_count=args.samples,
                engines_filter=engines_filter,
                evaluator_model=args.evaluator_model,
                output_path=args.output,
                run_id=getattr(args, 'run_id', None),
            )
        elif args.resume:
            resume_benchmark()
        elif args.show_results:
            show_results(args.output)
        elif args.clean:
            clean_state()
        elif args.test_upgrade:
            # Determine sample count
            if args.quick:
                samples = 3
            elif args.extended:
                samples = 10
            elif args.samples:
                samples = args.samples
            else:
                samples = 3  # Default for upgrade testing
            test_upgrade(
                component=args.test_upgrade,
                samples=samples,
                target_version=args.target_version,
                preserve_test_env=args.preserve_test_env,
            )
        elif args.list_components:
            list_components()
    except KeyboardInterrupt:
        console.print("\n[yellow]Benchmark interrupted. State saved for resume.[/yellow]")
        sys.exit(1)
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        logger.exception("Benchmark failed")
        sys.exit(1)


if __name__ == "__main__":
    main()
