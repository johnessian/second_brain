"""
Diarization Benchmark - Speaker count and boundary evaluation.

Benchmarks diarization models using:
- Speaker count accuracy (detected vs ground truth)
- GenAI-based boundary naturalness evaluation

Week 3 Tasks:
- Task 3.2: Speaker Count Evaluator
- Task 3.4: Diarization Benchmark Runner
"""

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any

from backend.benchmarking.engines.base import DiarizationEngine, DiarizationResult
from backend.benchmarking.corpus_manager import BenchmarkSample

logger = logging.getLogger(__name__)


@dataclass
class SpeakerCountResult:
    """Result from speaker count evaluation."""
    detected_count: int
    ground_truth_count: int
    correct: bool
    difference: int  # positive = over-detection, negative = under-detection
    over_detection: bool
    under_detection: bool


@dataclass
class DiarizationBenchmarkResult:
    """Result from a single diarization benchmark."""
    engine_name: str
    sample_id: str
    detected_speaker_count: int
    ground_truth_speaker_count: int
    speaker_count_correct: bool
    segments: List[dict] = field(default_factory=list)  # With speaker labels
    speakers: List[str] = field(default_factory=list)  # Unique speaker labels
    processing_time: float = 0.0
    boundary_naturalness: Optional[float] = None  # From GenAI (1-10)
    formatted_diarization: str = ""  # For GenAI evaluation


class DiarizationBenchmark:
    """Runs diarization benchmarks with speaker count and GenAI evaluation.

    Task 3.2: Speaker Count Evaluator
    Task 3.4: Diarization Benchmark Runner
    """

    def __init__(self, state_manager=None, genai_evaluator=None):
        """Initialize the diarization benchmark.

        Args:
            state_manager: StateManager for saving progress
            genai_evaluator: GenAIEvaluator for boundary evaluation
        """
        self.state_manager = state_manager
        self.genai_evaluator = genai_evaluator

    # =========================================================================
    # Task 3.2: Speaker Count Evaluator
    # =========================================================================

    def evaluate_speaker_count(
        self,
        detected_count: int,
        ground_truth_count: int
    ) -> SpeakerCountResult:
        """Evaluate speaker count accuracy.

        Args:
            detected_count: Number of speakers detected by diarization
            ground_truth_count: Known true speaker count

        Returns:
            SpeakerCountResult with accuracy metrics
        """
        difference = detected_count - ground_truth_count
        return SpeakerCountResult(
            detected_count=detected_count,
            ground_truth_count=ground_truth_count,
            correct=detected_count == ground_truth_count,
            difference=difference,
            over_detection=difference > 0,
            under_detection=difference < 0,
        )

    def calculate_speaker_count_accuracy(
        self,
        results: List[DiarizationBenchmarkResult]
    ) -> Dict[str, Any]:
        """Calculate aggregate speaker count accuracy metrics.

        Args:
            results: List of benchmark results

        Returns:
            Dict with accuracy metrics:
            - exact_match_rate: % of samples with correct speaker count
            - over_detection_rate: % of samples with too many speakers
            - under_detection_rate: % of samples with too few speakers
            - avg_difference: Average difference from ground truth
        """
        if not results:
            return {
                "exact_match_rate": 0.0,
                "over_detection_rate": 0.0,
                "under_detection_rate": 0.0,
                "avg_difference": 0.0,
                "sample_count": 0,
            }

        exact_matches = sum(1 for r in results if r.speaker_count_correct)
        over_detections = sum(
            1 for r in results
            if r.detected_speaker_count > r.ground_truth_speaker_count
        )
        under_detections = sum(
            1 for r in results
            if r.detected_speaker_count < r.ground_truth_speaker_count
        )
        differences = [
            r.detected_speaker_count - r.ground_truth_speaker_count
            for r in results
        ]

        n = len(results)
        return {
            "exact_match_rate": exact_matches / n,
            "over_detection_rate": over_detections / n,
            "under_detection_rate": under_detections / n,
            "avg_difference": sum(differences) / n,
            "exact_matches": exact_matches,
            "over_detections": over_detections,
            "under_detections": under_detections,
            "sample_count": n,
        }

    # =========================================================================
    # Task 3.4: Diarization Benchmark Runner
    # =========================================================================

    def run_benchmark(
        self,
        engine: DiarizationEngine,
        sample: BenchmarkSample,
        transcript_segments: List[dict],
        save_state: bool = True
    ) -> DiarizationBenchmarkResult:
        """Run a single diarization benchmark.

        Args:
            engine: DiarizationEngine to benchmark
            sample: BenchmarkSample to process
            transcript_segments: Transcription segments to assign speakers to
            save_state: Whether to save state after completion

        Returns:
            DiarizationBenchmarkResult with speaker assignments and metrics
        """
        logger.info(f"Benchmarking {engine.name} on sample {sample.id}")

        # Ensure engine is loaded
        if not engine.is_loaded:
            if not engine.load_model():
                raise RuntimeError(f"Failed to load engine {engine.name}")

        try:
            # Run diarization
            result = engine.diarize(sample.audio_path, transcript_segments)

            # Get ground truth speaker count from sample metadata
            ground_truth_count = sample.metadata.get("speaker_count", 0)

            # Evaluate speaker count
            speaker_count_result = self.evaluate_speaker_count(
                result.speaker_count,
                ground_truth_count
            )

            # Format segments for GenAI evaluation
            formatted = self.format_diarization_for_evaluation(result.segments)

            benchmark_result = DiarizationBenchmarkResult(
                engine_name=engine.name,
                sample_id=sample.id,
                detected_speaker_count=result.speaker_count,
                ground_truth_speaker_count=ground_truth_count,
                speaker_count_correct=speaker_count_result.correct,
                segments=result.segments,
                speakers=result.speakers,
                processing_time=result.processing_time,
                formatted_diarization=formatted,
            )

            # Save state after each sample
            if save_state and self.state_manager:
                self.state_manager.add_diarization_result(
                    engine.name, sample.id, benchmark_result
                )
                self.state_manager.save_current()

            logger.info(
                f"  Completed: {result.speaker_count} speakers detected "
                f"(ground truth: {ground_truth_count}), "
                f"correct: {speaker_count_result.correct}"
            )

            return benchmark_result

        except Exception as e:
            logger.error(f"Benchmark failed for {engine.name} on {sample.id}: {e}")
            raise

    def run_all_benchmarks(
        self,
        engines: List[DiarizationEngine],
        samples: List[BenchmarkSample],
        transcript_results: Dict[str, List[dict]],
        unload_after_each: bool = True
    ) -> Dict[str, List[DiarizationBenchmarkResult]]:
        """Run benchmarks for all engines on all samples.

        Args:
            engines: List of DiarizationEngine to benchmark
            samples: List of BenchmarkSample to process
            transcript_results: Dict mapping sample_id to transcript segments
            unload_after_each: Whether to unload each engine after its samples

        Returns:
            Dict mapping engine name to list of results
        """
        all_results: Dict[str, List[DiarizationBenchmarkResult]] = {}

        for engine in engines:
            logger.info(f"=== Benchmarking diarization engine: {engine.name} ===")
            engine_results = []

            try:
                # Load engine
                if not engine.load_model():
                    logger.error(f"Failed to load {engine.name}, skipping")
                    continue

                # Process all samples
                for sample in samples:
                    try:
                        # Get transcript segments for this sample
                        transcript_segments = transcript_results.get(sample.id, [])

                        result = self.run_benchmark(
                            engine, sample, transcript_segments
                        )
                        engine_results.append(result)

                    except Exception as e:
                        logger.error(f"Sample {sample.id} failed: {e}")
                        # Continue with next sample

                all_results[engine.name] = engine_results

            finally:
                # Unload to free VRAM for next engine
                if unload_after_each:
                    engine.unload_model()

        return all_results

    def compare_diarizations(
        self,
        result_a: DiarizationBenchmarkResult,
        result_b: DiarizationBenchmarkResult,
    ) -> Dict[str, Any]:
        """Compare diarization results from two engines using GenAI.

        Args:
            result_a: Results from first engine
            result_b: Results from second engine

        Returns:
            Comparison result with winner and boundary naturalness scores
        """
        if not self.genai_evaluator:
            raise RuntimeError("GenAI evaluator not configured")

        return self.genai_evaluator.evaluate_diarization_boundaries(
            result_a.formatted_diarization,
            result_b.formatted_diarization,
            result_a.engine_name,
            result_b.engine_name,
            result_a.ground_truth_speaker_count,
        )

    def format_diarization_for_evaluation(
        self,
        segments: List[Dict[str, Any]]
    ) -> str:
        """Format diarization segments for GenAI evaluation.

        Args:
            segments: List of segments with speaker, text, start, end

        Returns:
            Formatted string like:
            [SPEAKER_00] (0:00-0:05): Hello, how are you?
            [SPEAKER_01] (0:05-0:08): I'm doing well, thanks.
        """
        lines = []
        for seg in segments:
            speaker = seg.get("speaker", "UNKNOWN")
            text = seg.get("text", "")
            start = seg.get("start", 0)
            end = seg.get("end", 0)

            # Format time as M:SS
            start_str = f"{int(start // 60)}:{int(start % 60):02d}"
            end_str = f"{int(end // 60)}:{int(end % 60):02d}"

            lines.append(f"[{speaker}] ({start_str}-{end_str}): {text}")

        return "\n".join(lines)

    def aggregate_results(
        self,
        all_results: Dict[str, List[DiarizationBenchmarkResult]]
    ) -> Dict[str, Any]:
        """Aggregate results per engine for summary reporting.

        Args:
            all_results: Dict mapping engine name to list of results

        Returns:
            Dict with aggregated metrics per engine
        """
        aggregated = {}

        for engine_name, results in all_results.items():
            if not results:
                continue

            # Calculate speaker count accuracy
            speaker_accuracy = self.calculate_speaker_count_accuracy(results)

            # Calculate processing time stats
            times = [r.processing_time for r in results]

            # Calculate boundary naturalness if available
            naturalness_values = [
                r.boundary_naturalness for r in results
                if r.boundary_naturalness is not None
            ]

            aggregated[engine_name] = {
                "sample_count": len(results),
                "speaker_count_accuracy": speaker_accuracy["exact_match_rate"],
                "over_detection_rate": speaker_accuracy["over_detection_rate"],
                "under_detection_rate": speaker_accuracy["under_detection_rate"],
                "avg_speaker_difference": speaker_accuracy["avg_difference"],
                "avg_processing_time": sum(times) / len(times) if times else None,
                "total_processing_time": sum(times),
                "avg_boundary_naturalness": (
                    sum(naturalness_values) / len(naturalness_values)
                    if naturalness_values else None
                ),
            }

        return aggregated

    def format_comparison_table(
        self,
        aggregated: Dict[str, Any],
        baseline_engine: str = None
    ) -> str:
        """Format aggregated results as a comparison table.

        Args:
            aggregated: Aggregated results from aggregate_results()
            baseline_engine: Engine name to use as baseline for speed comparison

        Returns:
            Formatted table string
        """
        if not aggregated:
            return "No results to display"

        # Find baseline for speed comparison
        if baseline_engine and baseline_engine in aggregated:
            baseline_time = aggregated[baseline_engine]["avg_processing_time"]
        else:
            baseline_time = list(aggregated.values())[0]["avg_processing_time"]

        lines = []
        lines.append("=" * 75)
        lines.append("DIARIZATION BENCHMARK RESULTS")
        lines.append("=" * 75)
        lines.append(
            f"{'Engine':<30} {'Spkr Acc':<12} {'Boundary':<12} {'Speed':<12} {'N':<8}"
        )
        lines.append("-" * 75)

        for engine_name, metrics in sorted(aggregated.items()):
            spkr_acc = metrics["speaker_count_accuracy"]
            spkr_str = f"{spkr_acc:.0%}" if spkr_acc is not None else "N/A"

            boundary = metrics.get("avg_boundary_naturalness")
            boundary_str = f"{boundary:.1f}/10" if boundary is not None else "N/A"

            avg_time = metrics["avg_processing_time"]
            if baseline_time and avg_time:
                speed_ratio = baseline_time / avg_time
                speed_str = f"{speed_ratio:.1f}x"
            else:
                speed_str = "N/A"

            lines.append(
                f"{engine_name:<30} {spkr_str:<12} {boundary_str:<12} "
                f"{speed_str:<12} {metrics['sample_count']:<8}"
            )

        lines.append("=" * 75)

        return "\n".join(lines)
