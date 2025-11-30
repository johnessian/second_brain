"""
Transcription Benchmark - WER calculation and transcription comparison.

Benchmarks transcription models using:
- Word Error Rate (WER) calculation with jiwer
- GenAI-based comparative evaluation
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Any
from pathlib import Path

# TODO: Add jiwer import when implementing
# from jiwer import wer, compute_measures


@dataclass
class TranscriptionBenchmarkResult:
    """Result from a single transcription benchmark."""
    engine_name: str
    sample_id: str
    transcript: str
    wer: Optional[float]  # Only for samples with ground truth
    substitutions: int = 0
    insertions: int = 0
    deletions: int = 0
    processing_time: float = 0.0
    vram_usage: Optional[float] = None


class TranscriptionBenchmark:
    """Runs transcription benchmarks with WER and GenAI evaluation."""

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
    ) -> Dict[str, Any]:
        """Calculate Word Error Rate between reference and hypothesis.

        Args:
            reference: Ground truth transcription
            hypothesis: Model-generated transcription
            normalize: Whether to normalize text before comparison

        Returns:
            Dictionary with WER and detailed error counts
        """
        # TODO: Implement in Week 2
        raise NotImplementedError("Will be implemented in Task 2.2")

    def normalize_text(self, text: str) -> str:
        """Normalize text for WER comparison.

        - Lowercase
        - Remove punctuation
        - Normalize whitespace
        """
        # TODO: Implement in Week 2
        raise NotImplementedError("Will be implemented in Task 2.2")

    def run_benchmark(
        self,
        engine,
        sample,
        save_state: bool = True
    ) -> TranscriptionBenchmarkResult:
        """Run a single transcription benchmark.

        Args:
            engine: TranscriptionEngine to benchmark
            sample: BenchmarkSample to transcribe
            save_state: Whether to save state after completion
        """
        # TODO: Implement in Week 2
        raise NotImplementedError("Will be implemented in Task 2.4")

    def compare_transcriptions(
        self,
        results: Dict[str, TranscriptionBenchmarkResult]
    ) -> Dict[str, Any]:
        """Compare transcription results across engines.

        Uses GenAI evaluator for existing conversations.
        """
        # TODO: Implement in Week 2
        raise NotImplementedError("Will be implemented in Task 2.4")

    def aggregate_results(
        self,
        all_results: List[TranscriptionBenchmarkResult]
    ) -> Dict[str, Any]:
        """Aggregate results per engine."""
        # TODO: Implement in Week 2
        raise NotImplementedError("Will be implemented in Task 2.4")
