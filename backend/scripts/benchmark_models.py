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
    ComplexMigrationReporter,
    MigrationStatus,
)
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

    # Check transcription models
    console.print("[cyan]Transcription Models:[/cyan]")
    trans_updates = detector.check_whisper_updates()
    if trans_updates:
        table = Table(box=box.ROUNDED)
        table.add_column("Model", style="white")
        table.add_column("Current", style="dim")
        table.add_column("Available", style="green")
        table.add_column("Migration", style="yellow")

        for update in trans_updates:
            table.add_row(
                update.get("name", "Unknown"),
                update.get("current_version", "N/A"),
                update.get("available_version", "N/A"),
                update.get("migration_type", "unknown"),
            )
        console.print(table)
    else:
        console.print("  [dim]No transcription model updates available.[/dim]")

    console.print()

    # Check diarization models
    console.print("[cyan]Diarization Models:[/cyan]")
    diar_updates = detector.check_pyannote_updates()
    if diar_updates:
        table = Table(box=box.ROUNDED)
        table.add_column("Model", style="white")
        table.add_column("Current", style="dim")
        table.add_column("Available", style="green")
        table.add_column("Migration", style="yellow")

        for update in diar_updates:
            table.add_row(
                update.get("name", "Unknown"),
                update.get("current_version", "N/A"),
                update.get("available_version", "N/A"),
                update.get("migration_type", "unknown"),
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
) -> None:
    """Run full benchmark suite."""
    run_id = str(uuid.uuid4())[:8]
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
    samples = corpus_manager.get_benchmark_samples(limit=target_samples)
    if not samples:
        console.print("[red]No samples available for benchmarking.[/red]")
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
            )
        elif args.resume:
            resume_benchmark()
        elif args.show_results:
            show_results(args.output)
        elif args.clean:
            clean_state()
    except KeyboardInterrupt:
        console.print("\n[yellow]Benchmark interrupted. State saved for resume.[/yellow]")
        sys.exit(1)
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        logger.exception("Benchmark failed")
        sys.exit(1)


if __name__ == "__main__":
    main()
