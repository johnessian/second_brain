"""
GenAI Evaluator - GPT-5 based comparative evaluation.

Uses GPT-5 (or configurable model) for:
- Transcription quality comparison ("which makes more sense?")
- Diarization boundary naturalness evaluation
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Literal
from pathlib import Path


@dataclass
class EvaluationResult:
    """Result from a GenAI evaluation."""
    winner: Literal["A", "B", "TIE"]
    confidence: float  # 0.0 to 1.0
    explanation: str
    model_used: str
    evaluation_count: int  # How many evaluations were run


@dataclass
class DiarizationEvaluationResult:
    """Result from a diarization GenAI evaluation."""
    winner: Literal["A", "B", "TIE"]
    confidence: float
    speaker_count_accuracy: Dict[str, bool]  # {"A": True, "B": False}
    boundary_naturalness: Dict[str, float]  # {"A": 7.5, "B": 8.2}
    explanation: str
    model_used: str


class GenAIEvaluator:
    """GenAI-based comparative evaluation using GPT-5 or configurable model."""

    DEFAULT_MODEL = "gpt-5"
    EVALUATIONS_PER_COMPARISON = 3
    AGREEMENT_THRESHOLD = 0.6

    def __init__(
        self,
        model: Optional[str] = None,
        evaluations_per_comparison: int = 3,
        agreement_threshold: float = 0.6
    ):
        """Initialize the GenAI evaluator.

        Args:
            model: OpenAI model to use (default: gpt-5)
            evaluations_per_comparison: Number of evaluations to run for reliability
            agreement_threshold: Required agreement ratio for reliable result
        """
        self.model = model or self.DEFAULT_MODEL
        self.evaluations_per_comparison = evaluations_per_comparison
        self.agreement_threshold = agreement_threshold
        self._prompts_dir = Path(__file__).parent / "prompts"

    def _load_prompt(self, prompt_name: str) -> str:
        """Load prompt template from file."""
        prompt_file = self._prompts_dir / prompt_name
        if prompt_file.exists():
            return prompt_file.read_text()
        raise FileNotFoundError(f"Prompt template not found: {prompt_file}")

    def compare_transcriptions(
        self,
        transcription_a: str,
        transcription_b: str,
        context: Optional[str] = None
    ) -> EvaluationResult:
        """Compare two transcriptions using GenAI.

        Runs multiple evaluations and requires agreement for reliable result.

        Args:
            transcription_a: First transcription
            transcription_b: Second transcription
            context: Optional context about the audio

        Returns:
            EvaluationResult with winner and confidence
        """
        # TODO: Implement in Week 2
        raise NotImplementedError("Will be implemented in Task 2.3")

    def evaluate_diarization_boundaries(
        self,
        diarization_a: str,  # Formatted transcript with speaker labels
        diarization_b: str,
        model_a_name: str,
        model_b_name: str
    ) -> DiarizationEvaluationResult:
        """Evaluate which diarization has more natural speaker boundaries.

        Args:
            diarization_a: First diarization (formatted text with speaker labels)
            diarization_b: Second diarization
            model_a_name: Name of model that produced A
            model_b_name: Name of model that produced B

        Returns:
            DiarizationEvaluationResult with winner and naturalness scores
        """
        # TODO: Implement in Week 3
        raise NotImplementedError("Will be implemented in Task 3.3")

    def _call_openai(self, prompt: str) -> Dict:
        """Call OpenAI API with prompt and parse JSON response."""
        # TODO: Implement in Week 2
        raise NotImplementedError("Will be implemented in Task 2.3")

    def _aggregate_evaluations(
        self,
        evaluations: List[Dict]
    ) -> EvaluationResult:
        """Aggregate multiple evaluations into single result.

        Requires >60% agreement for reliable result.
        """
        # TODO: Implement in Week 2
        raise NotImplementedError("Will be implemented in Task 2.3")
