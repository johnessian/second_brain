"""
Transcription Benchmark - WER calculation and transcription comparison.

Benchmarks transcription models using:
- Word Error Rate (WER) calculation with jiwer
- GenAI-based comparative evaluation
"""

import re
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any

import jiwer

from backend.benchmarking.engines.base import TranscriptionEngine, TranscriptionResult
from backend.benchmarking.corpus_manager import BenchmarkSample

logger = logging.getLogger(__name__)


@dataclass
class TranscriptionBenchmarkResult:
    """Result from a single transcription benchmark."""
    engine_name: str
    sample_id: str
    transcript: str
    wer: Optional[float] = None  # Only for samples with ground truth
    substitutions: int = 0
    insertions: int = 0
    deletions: int = 0
    processing_time: float = 0.0
    vram_usage: Optional[float] = None


@dataclass
class WERResult:
    """Detailed WER calculation result."""
    wer: float  # Word Error Rate (0.0 to 1.0+)
    mer: float  # Match Error Rate
    wil: float  # Word Information Lost
    wip: float  # Word Information Preserved
    substitutions: int
    insertions: int
    deletions: int
    hits: int  # Correct words
    reference_words: int
    hypothesis_words: int


class TranscriptionBenchmark:
    """Runs transcription benchmarks with WER and GenAI evaluation."""

    # Text normalization transforms
    NORMALIZATION_TRANSFORMS = jiwer.Compose([
        jiwer.ToLowerCase(),
        jiwer.RemoveMultipleSpaces(),
        jiwer.Strip(),
        jiwer.RemovePunctuation(),
        jiwer.ReduceToListOfListOfWords(),
    ])

    def __init__(self, state_manager=None, genai_evaluator=None):
        """Initialize the transcription benchmark.

        Args:
            state_manager: StateManager for saving progress
            genai_evaluator: GenAIEvaluator for comparative evaluation
        """
        self.state_manager = state_manager
        self.genai_evaluator = genai_evaluator

    def calculate_wer(
        self,
        reference: str,
        hypothesis: str,
        normalize: bool = True
    ) -> WERResult:
        """Calculate Word Error Rate between reference and hypothesis.

        Uses jiwer library for accurate WER calculation with detailed metrics.

        Args:
            reference: Ground truth transcription
            hypothesis: Model-generated transcription
            normalize: Whether to normalize text before comparison

        Returns:
            WERResult with WER and detailed error counts

        Example:
            >>> benchmark = TranscriptionBenchmark()
            >>> result = benchmark.calculate_wer(
            ...     "hello world how are you",
            ...     "hello word how are you"
            ... )
            >>> print(f"WER: {result.wer:.2%}")
            WER: 20.00%
        """
        if not reference or not hypothesis:
            logger.warning("Empty reference or hypothesis for WER calculation")
            return WERResult(
                wer=1.0 if not hypothesis else 0.0,
                mer=1.0 if not hypothesis else 0.0,
                wil=1.0 if not hypothesis else 0.0,
                wip=0.0,
                substitutions=0,
                insertions=0,
                deletions=len(reference.split()) if reference else 0,
                hits=0,
                reference_words=len(reference.split()) if reference else 0,
                hypothesis_words=len(hypothesis.split()) if hypothesis else 0,
            )

        # Normalize if requested
        if normalize:
            reference = self.normalize_text(reference)
            hypothesis = self.normalize_text(hypothesis)

        try:
            # Calculate all measures at once
            measures = jiwer.compute_measures(
                reference,
                hypothesis,
                truth_transform=self.NORMALIZATION_TRANSFORMS if normalize else None,
                hypothesis_transform=self.NORMALIZATION_TRANSFORMS if normalize else None,
            )

            return WERResult(
                wer=measures["wer"],
                mer=measures["mer"],
                wil=measures["wil"],
                wip=measures["wip"],
                substitutions=measures["substitutions"],
                insertions=measures["insertions"],
                deletions=measures["deletions"],
                hits=measures["hits"],
                reference_words=len(reference.split()),
                hypothesis_words=len(hypothesis.split()),
            )

        except Exception as e:
            logger.error(f"WER calculation failed: {e}")
            raise

    def normalize_text(self, text: str) -> str:
        """Normalize text for WER comparison.

        - Lowercase
        - Remove punctuation
        - Normalize whitespace

        Args:
            text: Raw text to normalize

        Returns:
            Normalized text string
        """
        if not text:
            return ""

        # Lowercase
        text = text.lower()

        # Remove punctuation (but keep apostrophes in contractions)
        text = re.sub(r"[^\w\s']", "", text)
        text = re.sub(r"'\s", " ", text)  # Remove trailing apostrophes
        text = re.sub(r"\s'", " ", text)  # Remove leading apostrophes

        # Normalize whitespace
        text = " ".join(text.split())

        return text.strip()

    def run_benchmark(
        self,
        engine: TranscriptionEngine,
        sample: BenchmarkSample,
        save_state: bool = True
    ) -> TranscriptionBenchmarkResult:
        """Run a single transcription benchmark.

        Args:
            engine: TranscriptionEngine to benchmark
            sample: BenchmarkSample to transcribe
            save_state: Whether to save state after completion

        Returns:
            TranscriptionBenchmarkResult with transcript and metrics
        """
        logger.info(f"Benchmarking {engine.name} on sample {sample.id}")

        # Ensure engine is loaded
        if not engine.is_loaded:
            if not engine.load_model():
                raise RuntimeError(f"Failed to load engine {engine.name}")

        try:
            # Run transcription
            result = engine.transcribe(sample.audio_path)

            # Calculate WER if ground truth available
            wer_result = None
            if sample.reference_transcript:
                wer_result = self.calculate_wer(
                    sample.reference_transcript,
                    result.full_text
                )

            benchmark_result = TranscriptionBenchmarkResult(
                engine_name=engine.name,
                sample_id=sample.id,
                transcript=result.full_text,
                wer=wer_result.wer if wer_result else None,
                substitutions=wer_result.substitutions if wer_result else 0,
                insertions=wer_result.insertions if wer_result else 0,
                deletions=wer_result.deletions if wer_result else 0,
                processing_time=result.processing_time,
                vram_usage=result.vram_usage,
            )

            # Save state after each sample
            if save_state and self.state_manager:
                self.state_manager.add_transcription_result(
                    engine.name, sample.id, benchmark_result
                )
                self.state_manager.save_current()

            logger.info(
                f"  Completed: WER={benchmark_result.wer:.2%}" if benchmark_result.wer is not None
                else f"  Completed: No ground truth for WER"
            )

            return benchmark_result

        except Exception as e:
            logger.error(f"Benchmark failed for {engine.name} on {sample.id}: {e}")
            raise

    def run_all_benchmarks(
        self,
        engines: List[TranscriptionEngine],
        samples: List[BenchmarkSample],
        unload_after_each: bool = True
    ) -> Dict[str, List[TranscriptionBenchmarkResult]]:
        """Run benchmarks for all engines on all samples.

        Args:
            engines: List of TranscriptionEngine to benchmark
            samples: List of BenchmarkSample to transcribe
            unload_after_each: Whether to unload each engine after its samples

        Returns:
            Dict mapping engine name to list of results
        """
        all_results: Dict[str, List[TranscriptionBenchmarkResult]] = {}

        for engine in engines:
            logger.info(f"=== Benchmarking engine: {engine.name} ===")
            engine_results = []

            try:
                # Load engine
                if not engine.load_model():
                    logger.error(f"Failed to load {engine.name}, skipping")
                    continue

                # Process all samples
                for sample in samples:
                    try:
                        result = self.run_benchmark(engine, sample)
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

    def compare_transcriptions(
        self,
        results_a: TranscriptionBenchmarkResult,
        results_b: TranscriptionBenchmarkResult,
    ) -> Dict[str, Any]:
        """Compare transcription results from two engines using GenAI.

        Uses GenAI evaluator for existing conversations without ground truth.

        Args:
            results_a: Results from first engine
            results_b: Results from second engine

        Returns:
            Comparison result with winner and explanation
        """
        if not self.genai_evaluator:
            raise RuntimeError("GenAI evaluator not configured")

        return self.genai_evaluator.compare_transcriptions(
            results_a.transcript,
            results_b.transcript,
            context=f"Sample: {results_a.sample_id}"
        )

    def aggregate_results(
        self,
        all_results: Dict[str, List[TranscriptionBenchmarkResult]]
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

            # Calculate averages
            wer_values = [r.wer for r in results if r.wer is not None]
            times = [r.processing_time for r in results]

            aggregated[engine_name] = {
                "sample_count": len(results),
                "avg_wer": sum(wer_values) / len(wer_values) if wer_values else None,
                "min_wer": min(wer_values) if wer_values else None,
                "max_wer": max(wer_values) if wer_values else None,
                "avg_processing_time": sum(times) / len(times) if times else None,
                "total_processing_time": sum(times),
                "total_substitutions": sum(r.substitutions for r in results),
                "total_insertions": sum(r.insertions for r in results),
                "total_deletions": sum(r.deletions for r in results),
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
        lines.append("=" * 70)
        lines.append("TRANSCRIPTION BENCHMARK RESULTS")
        lines.append("=" * 70)
        lines.append(f"{'Engine':<25} {'Avg WER':<12} {'Speed':<12} {'Samples':<10}")
        lines.append("-" * 70)

        for engine_name, metrics in sorted(aggregated.items()):
            avg_wer = metrics["avg_wer"]
            wer_str = f"{avg_wer:.1%}" if avg_wer is not None else "N/A"

            avg_time = metrics["avg_processing_time"]
            if baseline_time and avg_time:
                speed_ratio = baseline_time / avg_time
                speed_str = f"{speed_ratio:.1f}x"
            else:
                speed_str = "N/A"

            lines.append(
                f"{engine_name:<25} {wer_str:<12} {speed_str:<12} {metrics['sample_count']:<10}"
            )

        lines.append("=" * 70)

        return "\n".join(lines)
