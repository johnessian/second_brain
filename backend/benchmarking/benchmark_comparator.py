"""
BenchmarkComparator - Compare benchmark results between environments.

Phase 14.5: Compares production baseline vs test candidate results.

Key features:
- Calculate deltas for WER, speaker accuracy, speed
- Determine winner (baseline, candidate, tie)
- Generate natural language recommendations
- Support confidence levels based on sample size
"""

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box

from backend.benchmarking.cross_venv_runner import SubprocessBenchmarkResult
from backend.benchmarking.state_manager import BenchmarkState

logger = logging.getLogger(__name__)


@dataclass
class MetricComparison:
    """Comparison of a single metric."""

    name: str
    baseline_value: float
    candidate_value: float
    delta: float  # Positive = candidate better for most metrics
    improvement_pct: float
    winner: str  # "baseline", "candidate", or "tie"
    is_better_when_lower: bool = True  # For WER, lower is better


@dataclass
class ComparisonResult:
    """Complete comparison between baseline and candidate benchmarks."""

    baseline_run_id: str
    candidate_run_id: str
    component_tested: str
    baseline_version: str
    candidate_version: str

    # Individual metric comparisons
    metrics: List[MetricComparison] = field(default_factory=list)

    # Aggregated metrics
    wer_baseline: Optional[float] = None
    wer_candidate: Optional[float] = None
    wer_improvement: Optional[float] = None  # Negative = worse (higher WER)

    speaker_accuracy_baseline: Optional[float] = None
    speaker_accuracy_candidate: Optional[float] = None
    speaker_accuracy_improvement: Optional[float] = None

    speed_baseline: Optional[float] = None  # samples/second
    speed_candidate: Optional[float] = None
    speed_change: Optional[float] = None  # Positive = faster

    # Overall verdict
    winner: str = "tie"  # "baseline", "candidate", "tie"
    recommendation: str = ""
    confidence: str = "low"  # "high", "medium", "low"
    samples_compared: int = 0

    # Raw data for debugging
    baseline_success: bool = True
    candidate_success: bool = True


class BenchmarkComparator:
    """Compare benchmark results between production and test environments."""

    # Thresholds for determining winner
    WER_THRESHOLD = 0.02  # 2% difference needed to declare winner
    SPEAKER_ACCURACY_THRESHOLD = 0.05  # 5% difference
    SPEED_THRESHOLD = 0.10  # 10% speed difference

    # Confidence thresholds based on sample count
    HIGH_CONFIDENCE_SAMPLES = 10
    MEDIUM_CONFIDENCE_SAMPLES = 5

    def __init__(self):
        """Initialize the comparator."""
        self.console = Console()

    def compare(
        self,
        baseline: SubprocessBenchmarkResult,
        candidate: SubprocessBenchmarkResult
    ) -> ComparisonResult:
        """Generate detailed comparison between baseline and candidate.

        Args:
            baseline: Production baseline benchmark result.
            candidate: Test candidate benchmark result.

        Returns:
            ComparisonResult with detailed comparison.
        """
        result = ComparisonResult(
            baseline_run_id=baseline.run_id,
            candidate_run_id=candidate.run_id,
            component_tested=baseline.component,
            baseline_version=baseline.component_version,
            candidate_version=candidate.component_version,
            baseline_success=baseline.success,
            candidate_success=candidate.success,
        )

        # If either benchmark failed, we can't compare
        if not baseline.success or not candidate.success:
            result.winner = "inconclusive"
            result.recommendation = self._generate_failure_recommendation(baseline, candidate)
            result.confidence = "low"
            return result

        # Extract metrics from state
        if baseline.state and candidate.state:
            result.samples_compared = min(
                baseline.state.completed_samples,
                candidate.state.completed_samples
            )

            # Compare based on benchmark type
            if baseline.benchmark_type == "diarization":
                self._compare_diarization(baseline.state, candidate.state, result)
            else:
                self._compare_transcription(baseline.state, candidate.state, result)

            # Add speed comparison
            self._compare_speed(baseline, candidate, result)

        # Determine overall winner
        result.winner = self._determine_winner(result)
        result.confidence = self._determine_confidence(result)
        result.recommendation = self._generate_recommendation(result)

        return result

    def _compare_diarization(
        self,
        baseline_state: BenchmarkState,
        candidate_state: BenchmarkState,
        result: ComparisonResult
    ) -> None:
        """Compare diarization-specific metrics.

        Args:
            baseline_state: Baseline benchmark state.
            candidate_state: Candidate benchmark state.
            result: ComparisonResult to populate.
        """
        baseline_results = baseline_state.diarization_results
        candidate_results = candidate_state.diarization_results

        # Calculate average speaker accuracy across engines
        baseline_accuracies = []
        candidate_accuracies = []

        for engine_name, samples in baseline_results.items():
            for sample_id, sample_result in samples.items():
                if "speaker_count_accuracy" in sample_result:
                    baseline_accuracies.append(sample_result["speaker_count_accuracy"])

        for engine_name, samples in candidate_results.items():
            for sample_id, sample_result in samples.items():
                if "speaker_count_accuracy" in sample_result:
                    candidate_accuracies.append(sample_result["speaker_count_accuracy"])

        if baseline_accuracies and candidate_accuracies:
            result.speaker_accuracy_baseline = sum(baseline_accuracies) / len(baseline_accuracies)
            result.speaker_accuracy_candidate = sum(candidate_accuracies) / len(candidate_accuracies)
            result.speaker_accuracy_improvement = (
                result.speaker_accuracy_candidate - result.speaker_accuracy_baseline
            )

            # Add to metrics list
            result.metrics.append(MetricComparison(
                name="Speaker Accuracy",
                baseline_value=result.speaker_accuracy_baseline,
                candidate_value=result.speaker_accuracy_candidate,
                delta=result.speaker_accuracy_improvement,
                improvement_pct=(
                    (result.speaker_accuracy_improvement / result.speaker_accuracy_baseline * 100)
                    if result.speaker_accuracy_baseline > 0 else 0
                ),
                winner=self._metric_winner(
                    result.speaker_accuracy_baseline,
                    result.speaker_accuracy_candidate,
                    self.SPEAKER_ACCURACY_THRESHOLD,
                    is_better_when_lower=False
                ),
                is_better_when_lower=False
            ))

    def _compare_transcription(
        self,
        baseline_state: BenchmarkState,
        candidate_state: BenchmarkState,
        result: ComparisonResult
    ) -> None:
        """Compare transcription-specific metrics (WER).

        Args:
            baseline_state: Baseline benchmark state.
            candidate_state: Candidate benchmark state.
            result: ComparisonResult to populate.
        """
        baseline_results = baseline_state.transcription_results
        candidate_results = candidate_state.transcription_results

        # Calculate average WER across engines
        baseline_wers = []
        candidate_wers = []

        for engine_name, samples in baseline_results.items():
            for sample_id, sample_result in samples.items():
                if "wer" in sample_result:
                    baseline_wers.append(sample_result["wer"])

        for engine_name, samples in candidate_results.items():
            for sample_id, sample_result in samples.items():
                if "wer" in sample_result:
                    candidate_wers.append(sample_result["wer"])

        if baseline_wers and candidate_wers:
            result.wer_baseline = sum(baseline_wers) / len(baseline_wers)
            result.wer_candidate = sum(candidate_wers) / len(candidate_wers)
            # For WER, lower is better, so improvement is baseline - candidate
            result.wer_improvement = result.wer_baseline - result.wer_candidate

            result.metrics.append(MetricComparison(
                name="Word Error Rate",
                baseline_value=result.wer_baseline,
                candidate_value=result.wer_candidate,
                delta=-result.wer_improvement,  # Negative delta = improvement for WER
                improvement_pct=(
                    (result.wer_improvement / result.wer_baseline * 100)
                    if result.wer_baseline > 0 else 0
                ),
                winner=self._metric_winner(
                    result.wer_baseline,
                    result.wer_candidate,
                    self.WER_THRESHOLD,
                    is_better_when_lower=True
                ),
                is_better_when_lower=True
            ))

    def _compare_speed(
        self,
        baseline: SubprocessBenchmarkResult,
        candidate: SubprocessBenchmarkResult,
        result: ComparisonResult
    ) -> None:
        """Compare processing speed.

        Args:
            baseline: Baseline subprocess result.
            candidate: Candidate subprocess result.
            result: ComparisonResult to populate.
        """
        if result.samples_compared > 0:
            result.speed_baseline = result.samples_compared / baseline.duration_seconds
            result.speed_candidate = result.samples_compared / candidate.duration_seconds
            result.speed_change = (
                (result.speed_candidate - result.speed_baseline) / result.speed_baseline
                if result.speed_baseline > 0 else 0
            )

            result.metrics.append(MetricComparison(
                name="Processing Speed",
                baseline_value=result.speed_baseline,
                candidate_value=result.speed_candidate,
                delta=result.speed_change,
                improvement_pct=result.speed_change * 100,
                winner=self._metric_winner(
                    result.speed_baseline,
                    result.speed_candidate,
                    self.SPEED_THRESHOLD,
                    is_better_when_lower=False
                ),
                is_better_when_lower=False
            ))

    def _metric_winner(
        self,
        baseline: float,
        candidate: float,
        threshold: float,
        is_better_when_lower: bool
    ) -> str:
        """Determine winner for a single metric.

        Args:
            baseline: Baseline value.
            candidate: Candidate value.
            threshold: Minimum difference to declare a winner.
            is_better_when_lower: If True, lower values are better.

        Returns:
            "baseline", "candidate", or "tie".
        """
        if baseline == 0 and candidate == 0:
            return "tie"

        diff = abs(candidate - baseline) / max(baseline, candidate, 0.001)

        if diff < threshold:
            return "tie"

        if is_better_when_lower:
            return "candidate" if candidate < baseline else "baseline"
        else:
            return "candidate" if candidate > baseline else "baseline"

    def _determine_winner(self, result: ComparisonResult) -> str:
        """Determine overall winner based on all metrics.

        Args:
            result: ComparisonResult with metric comparisons.

        Returns:
            "baseline", "candidate", or "tie".
        """
        if not result.metrics:
            return "inconclusive"

        candidate_wins = sum(1 for m in result.metrics if m.winner == "candidate")
        baseline_wins = sum(1 for m in result.metrics if m.winner == "baseline")

        # Weight accuracy metrics more heavily than speed
        accuracy_metrics = [m for m in result.metrics if "Accuracy" in m.name or "Error" in m.name]
        for m in accuracy_metrics:
            if m.winner == "candidate":
                candidate_wins += 1
            elif m.winner == "baseline":
                baseline_wins += 1

        if candidate_wins > baseline_wins:
            return "candidate"
        elif baseline_wins > candidate_wins:
            return "baseline"
        else:
            return "tie"

    def _determine_confidence(self, result: ComparisonResult) -> str:
        """Determine confidence level based on sample count and result clarity.

        Args:
            result: ComparisonResult.

        Returns:
            "high", "medium", or "low".
        """
        if result.samples_compared >= self.HIGH_CONFIDENCE_SAMPLES:
            return "high"
        elif result.samples_compared >= self.MEDIUM_CONFIDENCE_SAMPLES:
            return "medium"
        else:
            return "low"

    def _generate_recommendation(self, result: ComparisonResult) -> str:
        """Generate natural language recommendation.

        Args:
            result: ComparisonResult.

        Returns:
            Recommendation string.
        """
        component = result.component_tested
        candidate_version = result.candidate_version

        if result.winner == "candidate":
            confidence_text = {
                "high": "strongly recommend",
                "medium": "recommend",
                "low": "tentatively suggest"
            }.get(result.confidence, "suggest")

            improvements = []
            for m in result.metrics:
                if m.winner == "candidate" and abs(m.improvement_pct) > 1:
                    if m.is_better_when_lower:
                        improvements.append(f"{m.name} improved by {abs(m.improvement_pct):.1f}%")
                    else:
                        improvements.append(f"{m.name} improved by {m.improvement_pct:.1f}%")

            improvement_text = " and ".join(improvements[:2]) if improvements else "marginal improvements"

            return (
                f"UPGRADE RECOMMENDED: We {confidence_text} upgrading {component} to "
                f"{candidate_version}. {improvement_text.capitalize()}."
            )

        elif result.winner == "baseline":
            regressions = []
            for m in result.metrics:
                if m.winner == "baseline" and abs(m.improvement_pct) > 1:
                    regressions.append(f"{m.name} regressed by {abs(m.improvement_pct):.1f}%")

            regression_text = ", ".join(regressions[:2]) if regressions else "slight regressions"

            return (
                f"KEEP CURRENT: The current version of {component} performs better. "
                f"Upgrade shows: {regression_text}."
            )

        else:
            return (
                f"NO CLEAR WINNER: Results are inconclusive for {component} upgrade. "
                f"Consider running with more samples for higher confidence."
            )

    def _generate_failure_recommendation(
        self,
        baseline: SubprocessBenchmarkResult,
        candidate: SubprocessBenchmarkResult
    ) -> str:
        """Generate recommendation when benchmarks failed.

        Args:
            baseline: Baseline result.
            candidate: Candidate result.

        Returns:
            Recommendation string.
        """
        if not baseline.success and not candidate.success:
            return (
                "BENCHMARKS FAILED: Both baseline and candidate benchmarks failed. "
                "Check error logs for details."
            )
        elif not baseline.success:
            return (
                f"BASELINE FAILED: Production benchmark failed: {baseline.error_message}. "
                "Cannot compare without baseline."
            )
        else:
            return (
                f"CANDIDATE FAILED: Test benchmark failed: {candidate.error_message}. "
                "The upgrade may have compatibility issues."
            )

    def display_comparison(self, result: ComparisonResult) -> None:
        """Display comparison results in a formatted table.

        Args:
            result: ComparisonResult to display.
        """
        # Header
        self.console.print()
        self.console.print(
            Panel(
                f"[bold]Component:[/bold] {result.component_tested}\n"
                f"[bold]Baseline:[/bold] {result.baseline_version}\n"
                f"[bold]Candidate:[/bold] {result.candidate_version}\n"
                f"[bold]Samples:[/bold] {result.samples_compared}",
                title="[bold cyan]Comparison Results[/bold cyan]",
                border_style="cyan"
            )
        )

        # Metrics table
        if result.metrics:
            table = Table(box=box.ROUNDED)
            table.add_column("Metric", style="white")
            table.add_column("Baseline", justify="right")
            table.add_column("Candidate", justify="right")
            table.add_column("Change", justify="right")
            table.add_column("Winner", justify="center")

            for m in result.metrics:
                # Format values based on metric type
                if "Error" in m.name or "Accuracy" in m.name:
                    baseline_str = f"{m.baseline_value:.1%}"
                    candidate_str = f"{m.candidate_value:.1%}"
                elif "Speed" in m.name:
                    baseline_str = f"{m.baseline_value:.2f}/s"
                    candidate_str = f"{m.candidate_value:.2f}/s"
                else:
                    baseline_str = f"{m.baseline_value:.3f}"
                    candidate_str = f"{m.candidate_value:.3f}"

                # Format change
                if m.improvement_pct > 0:
                    change_str = f"[green]+{m.improvement_pct:.1f}%[/green]"
                elif m.improvement_pct < 0:
                    change_str = f"[red]{m.improvement_pct:.1f}%[/red]"
                else:
                    change_str = "0%"

                # Winner indicator
                if m.winner == "candidate":
                    winner_str = "[green]\u2713 Candidate[/green]"
                elif m.winner == "baseline":
                    winner_str = "[yellow]\u2713 Baseline[/yellow]"
                else:
                    winner_str = "[dim]Tie[/dim]"

                table.add_row(m.name, baseline_str, candidate_str, change_str, winner_str)

            self.console.print(table)

        # Overall verdict
        if result.winner == "candidate":
            verdict_style = "green"
            verdict_icon = "\u2713"
        elif result.winner == "baseline":
            verdict_style = "yellow"
            verdict_icon = "\u2717"
        else:
            verdict_style = "dim"
            verdict_icon = "-"

        self.console.print()
        self.console.print(
            Panel(
                f"[{verdict_style}]{verdict_icon} {result.recommendation}[/{verdict_style}]\n\n"
                f"[dim]Confidence: {result.confidence.upper()}[/dim]",
                title=f"[bold {verdict_style}]Recommendation[/bold {verdict_style}]",
                border_style=verdict_style
            )
        )
