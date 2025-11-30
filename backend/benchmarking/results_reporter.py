"""
Results Reporter - Console output and JSON export.

Generates beautiful CLI output using rich library with:
- Summary tables for transcription and diarization
- Progress display during benchmarks
- Natural language recommendations
- Clear indication of SIMPLE vs COMPLEX migrations

Week 4 Task 4.1: Results Reporter
"""

import json
import logging
from dataclasses import dataclass, asdict, field
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path
from enum import Enum

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn
from rich.live import Live
from rich.layout import Layout
from rich.text import Text
from rich.markdown import Markdown
from rich import box

logger = logging.getLogger(__name__)


class MigrationType(Enum):
    """Type of migration required."""
    SIMPLE = "config_only"  # Just .env change
    COMPLEX = "code_change"  # Requires code modifications


@dataclass
class TranscriptionRecommendation:
    """Recommendation for transcription model."""
    current_model: str
    recommended_model: str
    migration_type: MigrationType
    wer_improvement: Optional[float]  # Percentage improvement
    speed_improvement: Optional[float]  # Speed multiplier
    genai_win_rate: float  # 0.0 to 1.0
    confidence: str  # "high", "medium", "low"
    explanation: str


@dataclass
class DiarizationRecommendation:
    """Recommendation for diarization model."""
    current_model: str
    recommended_model: str
    migration_type: MigrationType
    speaker_accuracy_improvement: Optional[float]
    boundary_naturalness_improvement: Optional[float]
    genai_win_rate: float
    confidence: str
    explanation: str
    migration_steps: List[str] = field(default_factory=list)


@dataclass
class BenchmarkReport:
    """Complete benchmark report."""
    run_id: str
    completed_at: str
    transcription_results: Dict[str, Any]
    diarization_results: Dict[str, Any]
    transcription_recommendation: Optional[TranscriptionRecommendation] = None
    diarization_recommendation: Optional[DiarizationRecommendation] = None
    total_samples: int = 0
    total_duration_seconds: float = 0.0


class ResultsReporter:
    """Generates benchmark result reports and recommendations.

    Uses rich library for beautiful console output with:
    - Tables for transcription and diarization results
    - Progress bars during benchmark execution
    - Colored recommendations with migration type indicators
    - JSON export for detailed results
    """

    def __init__(self, output_dir: Optional[str] = None):
        """Initialize the results reporter.

        Args:
            output_dir: Directory for JSON output files
        """
        self.output_dir = Path(output_dir) if output_dir else Path(".")
        self.console = Console()
        self._progress = None
        self._live = None

    # =========================================================================
    # Display Results
    # =========================================================================

    def display_results(
        self,
        transcription_results: Dict[str, Any],
        diarization_results: Dict[str, Any],
        show_recommendations: bool = True
    ) -> None:
        """Display benchmark results in console using rich library.

        Args:
            transcription_results: Aggregated transcription results per engine
            diarization_results: Aggregated diarization results per engine
            show_recommendations: Whether to show recommendations
        """
        self.console.print()
        self.console.rule("[bold blue]MODEL BENCHMARK RESULTS[/bold blue]")
        self.console.print()

        # Transcription results table
        if transcription_results:
            self._display_transcription_table(transcription_results)
            self.console.print()

        # Diarization results table
        if diarization_results:
            self._display_diarization_table(diarization_results)
            self.console.print()

        # Recommendations
        if show_recommendations:
            recommendations = self.generate_recommendations(
                transcription_results, diarization_results
            )
            self._display_recommendations(recommendations)

    def _display_transcription_table(self, results: Dict[str, Any]) -> None:
        """Display transcription results in a rich table."""
        table = Table(
            title="[bold]TRANSCRIPTION MODELS[/bold]",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold cyan"
        )

        table.add_column("Model", style="white", width=25)
        table.add_column("Avg WER", justify="right", style="green")
        table.add_column("GenAI Wins", justify="center")
        table.add_column("Speed", justify="right", style="yellow")
        table.add_column("Samples", justify="right")

        # Find baseline for speed comparison
        baseline_time = None
        for metrics in results.values():
            if "production" in metrics.get("engine_name", "").lower():
                baseline_time = metrics.get("avg_processing_time")
                break
        if baseline_time is None and results:
            baseline_time = list(results.values())[0].get("avg_processing_time")

        for engine_name, metrics in sorted(results.items()):
            # Format WER
            avg_wer = metrics.get("avg_wer")
            wer_str = f"{avg_wer:.1%}" if avg_wer is not None else "N/A"

            # Format GenAI wins (if available)
            genai_wins = metrics.get("genai_wins", 0)
            total_comparisons = metrics.get("total_comparisons", 0)
            if total_comparisons > 0:
                genai_str = f"{genai_wins}/{total_comparisons}"
            else:
                genai_str = "-"

            # Format speed
            avg_time = metrics.get("avg_processing_time")
            if baseline_time and avg_time and avg_time > 0:
                speed_ratio = baseline_time / avg_time
                if speed_ratio >= 1.5:
                    speed_str = f"[bold green]{speed_ratio:.1f}x ⚡[/bold green]"
                else:
                    speed_str = f"{speed_ratio:.1f}x"
            else:
                speed_str = "1.0x"

            # Mark current production model
            display_name = engine_name
            if "production" in engine_name.lower():
                display_name = f"{engine_name} [dim](current)[/dim]"

            table.add_row(
                display_name,
                wer_str,
                genai_str,
                speed_str,
                str(metrics.get("sample_count", 0))
            )

        self.console.print(table)

    def _display_diarization_table(self, results: Dict[str, Any]) -> None:
        """Display diarization results in a rich table."""
        table = Table(
            title="[bold]DIARIZATION MODELS[/bold]",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold cyan"
        )

        table.add_column("Model", style="white", width=30)
        table.add_column("Speaker Acc", justify="right", style="green")
        table.add_column("Boundary", justify="right")
        table.add_column("GenAI Wins", justify="center")
        table.add_column("Samples", justify="right")

        for engine_name, metrics in sorted(results.items()):
            # Format speaker accuracy
            spkr_acc = metrics.get("speaker_count_accuracy")
            spkr_str = f"{spkr_acc:.0%}" if spkr_acc is not None else "N/A"

            # Format boundary naturalness
            boundary = metrics.get("avg_boundary_naturalness")
            if boundary is not None:
                if boundary >= 7.5:
                    boundary_str = f"[green]{boundary:.1f}/10[/green]"
                elif boundary >= 5.0:
                    boundary_str = f"[yellow]{boundary:.1f}/10[/yellow]"
                else:
                    boundary_str = f"[red]{boundary:.1f}/10[/red]"
            else:
                boundary_str = "N/A"

            # GenAI wins
            genai_wins = metrics.get("genai_wins", 0)
            total_comparisons = metrics.get("total_comparisons", 0)
            genai_str = f"{genai_wins}/{total_comparisons}" if total_comparisons > 0 else "-"

            # Mark current production
            display_name = engine_name
            if "production" in engine_name.lower():
                display_name = f"{engine_name} [dim](current)[/dim]"

            table.add_row(
                display_name,
                spkr_str,
                boundary_str,
                genai_str,
                str(metrics.get("sample_count", 0))
            )

        self.console.print(table)

    def _display_recommendations(self, recommendations: Dict[str, Any]) -> None:
        """Display recommendations with migration type indicators."""
        self.console.print()
        self.console.rule("[bold]📊 RECOMMENDATIONS[/bold]")
        self.console.print()

        # Transcription recommendation
        trans_rec = recommendations.get("transcription")
        if trans_rec:
            self._display_single_recommendation(
                "TRANSCRIPTION",
                trans_rec,
                is_transcription=True
            )

        # Diarization recommendation
        diar_rec = recommendations.get("diarization")
        if diar_rec:
            self._display_single_recommendation(
                "DIARIZATION",
                diar_rec,
                is_transcription=False
            )

    def _display_single_recommendation(
        self,
        category: str,
        rec: Dict[str, Any],
        is_transcription: bool
    ) -> None:
        """Display a single recommendation panel."""
        migration_type = rec.get("migration_type", "unknown")
        recommended = rec.get("recommended_model", "No change")
        explanation = rec.get("explanation", "")
        confidence = rec.get("confidence", "medium")

        # Determine panel style based on migration type
        if migration_type == "config_only":
            title_style = "green"
            migration_label = "[green]SIMPLE[/green] (config change only)"
        elif migration_type == "code_change":
            title_style = "yellow"
            migration_label = "[yellow]COMPLEX[/yellow] (requires code changes)"
        else:
            title_style = "dim"
            migration_label = "No migration needed"

        # Build recommendation text
        lines = []
        if rec.get("should_migrate", False):
            lines.append(f"[bold]Recommended:[/bold] Migrate to [cyan]{recommended}[/cyan]")
            lines.append(f"[bold]Migration Type:[/bold] {migration_label}")

            # Add improvement metrics
            if is_transcription:
                wer_imp = rec.get("wer_improvement")
                speed_imp = rec.get("speed_improvement")
                if wer_imp:
                    lines.append(f"[bold]WER Improvement:[/bold] {wer_imp:+.1%}")
                if speed_imp:
                    lines.append(f"[bold]Speed:[/bold] {speed_imp:.1f}x faster")
            else:
                spkr_imp = rec.get("speaker_accuracy_improvement")
                bound_imp = rec.get("boundary_improvement")
                if spkr_imp:
                    lines.append(f"[bold]Speaker Accuracy:[/bold] +{spkr_imp:.0%}")
                if bound_imp:
                    lines.append(f"[bold]Boundary Naturalness:[/bold] +{bound_imp:.1f}/10")

            lines.append(f"\n{explanation}")

            # Add migration steps for complex migrations
            if migration_type == "code_change":
                steps = rec.get("migration_steps", [])
                if steps:
                    lines.append("\n[bold]Migration Steps:[/bold]")
                    for i, step in enumerate(steps, 1):
                        lines.append(f"  {i}. {step}")
                lines.append("\n[dim]See docs/PYANNOTE_4_MIGRATION_NOTES.md for full guide[/dim]")
        else:
            lines.append("[dim]No migration recommended at this time.[/dim]")
            lines.append(f"\n{explanation}")

        # Create panel
        panel = Panel(
            "\n".join(lines),
            title=f"[bold {title_style}]{category}[/bold {title_style}]",
            border_style=title_style,
            box=box.ROUNDED
        )
        self.console.print(panel)
        self.console.print()

    # =========================================================================
    # Generate Recommendations
    # =========================================================================

    def generate_recommendations(
        self,
        transcription_results: Dict[str, Any],
        diarization_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate natural language recommendations.

        Args:
            transcription_results: Aggregated transcription results
            diarization_results: Aggregated diarization results

        Returns:
            Dict with transcription and diarization recommendations
        """
        recommendations = {}

        # Transcription recommendation
        if transcription_results:
            recommendations["transcription"] = self._generate_transcription_recommendation(
                transcription_results
            )

        # Diarization recommendation
        if diarization_results:
            recommendations["diarization"] = self._generate_diarization_recommendation(
                diarization_results
            )

        return recommendations

    def _generate_transcription_recommendation(
        self,
        results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate transcription model recommendation."""
        # Find production (baseline) model
        production_metrics = None
        production_name = None
        for name, metrics in results.items():
            if "production" in name.lower():
                production_metrics = metrics
                production_name = name
                break

        if not production_metrics:
            return {
                "should_migrate": False,
                "explanation": "Could not identify production model for comparison."
            }

        # Find best alternative
        best_candidate = None
        best_score = 0
        production_wer = production_metrics.get("avg_wer", 0) or 0
        production_time = production_metrics.get("avg_processing_time", 1) or 1

        for name, metrics in results.items():
            if name == production_name:
                continue

            candidate_wer = metrics.get("avg_wer", 0) or 0
            candidate_time = metrics.get("avg_processing_time", 1) or 1

            # Score based on WER improvement and speed
            wer_improvement = production_wer - candidate_wer if production_wer > 0 else 0
            speed_ratio = production_time / candidate_time if candidate_time > 0 else 1

            # Simple scoring: 50% WER improvement weight, 50% speed weight
            score = (wer_improvement * 5) + (speed_ratio - 1) * 0.2

            if score > best_score:
                best_score = score
                best_candidate = {
                    "name": name,
                    "metrics": metrics,
                    "wer_improvement": wer_improvement,
                    "speed_ratio": speed_ratio,
                }

        if not best_candidate or best_score <= 0:
            return {
                "should_migrate": False,
                "explanation": "Current production model is performing well. No migration recommended."
            }

        # Determine migration type (transcription is always simple - just config change)
        migration_type = "config_only"

        return {
            "should_migrate": True,
            "recommended_model": best_candidate["name"],
            "migration_type": migration_type,
            "wer_improvement": best_candidate["wer_improvement"],
            "speed_improvement": best_candidate["speed_ratio"],
            "confidence": "high" if best_score > 0.5 else "medium",
            "explanation": f"Recommended based on {'faster speed' if best_candidate['speed_ratio'] > 1.5 else 'improved accuracy'}."
        }

    def _generate_diarization_recommendation(
        self,
        results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate diarization model recommendation."""
        # Find production model
        production_metrics = None
        production_name = None
        for name, metrics in results.items():
            if "production" in name.lower() or "3.4" in name:
                production_metrics = metrics
                production_name = name
                break

        if not production_metrics:
            return {
                "should_migrate": False,
                "explanation": "Could not identify production model for comparison."
            }

        # Find pyannote 4.0 candidate
        candidate_metrics = None
        candidate_name = None
        for name, metrics in results.items():
            if "4.0" in name or "community" in name.lower():
                candidate_metrics = metrics
                candidate_name = name
                break

        if not candidate_metrics:
            return {
                "should_migrate": False,
                "explanation": "No pyannote 4.0 candidate found in benchmark results."
            }

        # Compare metrics
        prod_accuracy = production_metrics.get("speaker_count_accuracy", 0) or 0
        cand_accuracy = candidate_metrics.get("speaker_count_accuracy", 0) or 0
        accuracy_improvement = cand_accuracy - prod_accuracy

        prod_boundary = production_metrics.get("avg_boundary_naturalness", 5) or 5
        cand_boundary = candidate_metrics.get("avg_boundary_naturalness", 5) or 5
        boundary_improvement = cand_boundary - prod_boundary

        # Determine if migration is worthwhile
        should_migrate = accuracy_improvement > 0.1 or boundary_improvement > 1.0

        if not should_migrate:
            return {
                "should_migrate": False,
                "recommended_model": candidate_name,
                "explanation": "Pyannote 4.0 does not show significant improvement over current version."
            }

        return {
            "should_migrate": True,
            "recommended_model": candidate_name,
            "migration_type": "code_change",  # Pyannote 4.0 requires code changes
            "speaker_accuracy_improvement": accuracy_improvement,
            "boundary_improvement": boundary_improvement,
            "confidence": "high" if accuracy_improvement > 0.15 else "medium",
            "explanation": f"Pyannote 4.0 shows {accuracy_improvement:.0%} better speaker accuracy and improved boundary detection.",
            "migration_steps": [
                "Update requirements.txt: pyannote.audio>=4.0.0",
                "Update transcription.py: use_auth_token -> token parameter",
                "Update model name to pyannote/speaker-diarization-community-1",
                "Use exclusive_speaker_diarization for cleaner boundaries",
                "Test thoroughly before production deployment"
            ]
        }

    # =========================================================================
    # Progress Display
    # =========================================================================

    def start_progress(self) -> Progress:
        """Start progress display for benchmark execution.

        Returns:
            Progress object for updating
        """
        self._progress = Progress(
            SpinnerColumn(),
            TextColumn("[bold blue]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeElapsedColumn(),
            console=self.console,
        )
        return self._progress

    def display_progress(
        self,
        current_sample: int,
        total_samples: int,
        current_engine: str,
        stage: str,
        elapsed_time: float,
        estimated_remaining: float
    ) -> None:
        """Display progress during benchmark execution.

        Args:
            current_sample: Current sample number
            total_samples: Total samples to process
            current_engine: Name of current engine
            stage: Current stage (e.g., "Transcribing", "Diarizing")
            elapsed_time: Time elapsed in seconds
            estimated_remaining: Estimated time remaining in seconds
        """
        # Format times
        elapsed_str = self._format_time(elapsed_time)
        remaining_str = self._format_time(estimated_remaining)

        # Create progress display
        progress_pct = (current_sample / total_samples * 100) if total_samples > 0 else 0

        panel_content = f"""
[bold]Overall Progress:[/bold] {current_sample}/{total_samples} ({progress_pct:.0f}%)

[bold]Current Engine:[/bold] {current_engine}
[bold]Stage:[/bold] {stage}

[bold]Time Elapsed:[/bold] {elapsed_str}
[bold]Est. Remaining:[/bold] {remaining_str}
        """.strip()

        panel = Panel(
            panel_content,
            title="[bold blue]MODEL BENCHMARK IN PROGRESS[/bold blue]",
            border_style="blue",
            box=box.DOUBLE
        )

        self.console.print(panel)

    def _format_time(self, seconds: float) -> str:
        """Format seconds as HH:MM:SS."""
        hours, remainder = divmod(int(seconds), 3600)
        minutes, secs = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    # =========================================================================
    # JSON Export
    # =========================================================================

    def export_json(
        self,
        report: BenchmarkReport,
        output_path: Optional[str] = None
    ) -> str:
        """Export detailed results to JSON file.

        Args:
            report: Complete benchmark report
            output_path: Custom output path (default: auto-generated)

        Returns:
            Path to the saved JSON file
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            self.output_dir.mkdir(parents=True, exist_ok=True)
            output_path = self.output_dir / f"benchmark_results_{timestamp}.json"
        else:
            output_path = Path(output_path)

        # Convert to dict, handling nested dataclasses
        report_dict = self._report_to_dict(report)

        with open(output_path, "w") as f:
            json.dump(report_dict, f, indent=2, default=str)

        self.console.print(f"\n[dim]Full results saved to:[/dim] {output_path}")
        return str(output_path)

    def _report_to_dict(self, report: BenchmarkReport) -> Dict[str, Any]:
        """Convert BenchmarkReport to serializable dict."""
        result = {
            "run_id": report.run_id,
            "completed_at": report.completed_at,
            "total_samples": report.total_samples,
            "total_duration_seconds": report.total_duration_seconds,
            "transcription_results": report.transcription_results,
            "diarization_results": report.diarization_results,
        }

        if report.transcription_recommendation:
            result["transcription_recommendation"] = asdict(report.transcription_recommendation)
            # Convert enum to string
            result["transcription_recommendation"]["migration_type"] = \
                report.transcription_recommendation.migration_type.value

        if report.diarization_recommendation:
            result["diarization_recommendation"] = asdict(report.diarization_recommendation)
            result["diarization_recommendation"]["migration_type"] = \
                report.diarization_recommendation.migration_type.value

        return result

    # =========================================================================
    # Migration Prompts
    # =========================================================================

    def prompt_migration(self, recommendation: Dict[str, Any]) -> bool:
        """Prompt user for migration decision.

        Only prompts for SIMPLE migrations (config changes).
        For COMPLEX migrations, just displays the guide.

        Args:
            recommendation: Recommendation dict with migration details

        Returns:
            True if user wants to migrate, False otherwise
        """
        if not recommendation.get("should_migrate", False):
            return False

        migration_type = recommendation.get("migration_type", "")

        if migration_type == "code_change":
            # Complex migration - just display info
            self.console.print(
                "\n[yellow]⚠️  This migration requires manual code changes.[/yellow]"
            )
            self.console.print(
                "[dim]Review the migration guide and apply changes manually.[/dim]"
            )
            return False

        # Simple migration - prompt user
        self.console.print()
        response = self.console.input(
            "[bold green]→ Would you like to migrate now?[/bold green] [y/N]: "
        )

        return response.lower().strip() in ("y", "yes")

    def display_migration_success(self, result: Dict[str, Any]) -> None:
        """Display migration success message."""
        self.console.print()
        self.console.print(
            Panel(
                f"[bold green]✓ Migration complete![/bold green]\n\n"
                f"Backup saved to: {result.get('backup_path', 'N/A')}\n"
                f"Changes made:\n" + "\n".join(f"  • {c}" for c in result.get("changes_made", [])),
                title="[bold green]MIGRATION SUCCESSFUL[/bold green]",
                border_style="green"
            )
        )

    def display_migration_failure(self, error: str, backup_path: str = None) -> None:
        """Display migration failure message."""
        self.console.print()
        content = f"[bold red]✗ Migration failed![/bold red]\n\n{error}"
        if backup_path:
            content += f"\n\n[dim]Rolled back from backup: {backup_path}[/dim]"

        self.console.print(
            Panel(
                content,
                title="[bold red]MIGRATION FAILED[/bold red]",
                border_style="red"
            )
        )
