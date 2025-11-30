"""
GenAI Evaluator - GPT-5 based comparative evaluation.

Uses GPT-5 (or configurable model) for:
- Transcription quality comparison ("which makes more sense?")
- Diarization boundary naturalness evaluation
"""

import json
import logging
from dataclasses import dataclass
from typing import Dict, List, Optional, Literal, Any
from pathlib import Path
from collections import Counter

from openai import OpenAI

from backend.config import settings

logger = logging.getLogger(__name__)


@dataclass
class EvaluationResult:
    """Result from a GenAI evaluation."""
    winner: Literal["A", "B", "TIE"]
    confidence: float  # 0.0 to 1.0
    explanation: str
    model_used: str
    evaluation_count: int  # How many evaluations were run
    agreement_ratio: float  # Ratio of evaluations that agreed
    is_reliable: bool  # True if agreement >= threshold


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

    DEFAULT_MODEL = "gpt-4o"  # Use gpt-4o as default (gpt-5 not yet available)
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
            model: OpenAI model to use (default: gpt-4o)
            evaluations_per_comparison: Number of evaluations to run for reliability
            agreement_threshold: Required agreement ratio for reliable result
        """
        self.model = model or self.DEFAULT_MODEL
        self.evaluations_per_comparison = evaluations_per_comparison
        self.agreement_threshold = agreement_threshold
        self._prompts_dir = Path(__file__).parent / "prompts"
        self._client = None

    @property
    def client(self) -> OpenAI:
        """Lazy-load OpenAI client."""
        if self._client is None:
            self._client = OpenAI(api_key=settings.OPENAI_API_KEY)
        return self._client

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
        logger.info(f"Comparing transcriptions using {self.model}")

        # Load prompt template
        prompt_template = self._load_prompt("transcription_compare.txt")

        # Format prompt
        prompt = prompt_template.format(
            transcription_a=transcription_a[:2000],  # Truncate for API limits
            transcription_b=transcription_b[:2000],
        )

        if context:
            prompt = f"Context: {context}\n\n{prompt}"

        # Run multiple evaluations
        evaluations = []
        for i in range(self.evaluations_per_comparison):
            try:
                result = self._call_openai(prompt)
                evaluations.append(result)
                logger.debug(f"Evaluation {i+1}: {result.get('winner')}")
            except Exception as e:
                logger.warning(f"Evaluation {i+1} failed: {e}")

        if not evaluations:
            raise RuntimeError("All evaluations failed")

        # Aggregate results
        return self._aggregate_evaluations(evaluations)

    def _call_openai(self, prompt: str) -> Dict[str, Any]:
        """Call OpenAI API with prompt and parse JSON response.

        Args:
            prompt: Formatted prompt to send

        Returns:
            Parsed JSON response from model
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert evaluator of speech transcription quality. Always respond with valid JSON only, no markdown or additional text."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3,  # Low temp for more consistent evaluations
                max_tokens=500,
                response_format={"type": "json_object"},
            )

            content = response.choices[0].message.content
            return json.loads(content)

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            raise
        except Exception as e:
            logger.error(f"OpenAI API call failed: {e}")
            raise

    def _aggregate_evaluations(
        self,
        evaluations: List[Dict[str, Any]]
    ) -> EvaluationResult:
        """Aggregate multiple evaluations into single result.

        Requires >60% agreement for reliable result.

        Args:
            evaluations: List of individual evaluation results

        Returns:
            EvaluationResult with aggregated winner and reliability flag
        """
        if not evaluations:
            raise ValueError("No evaluations to aggregate")

        # Count votes
        votes = Counter(e.get("winner", "TIE") for e in evaluations)
        total_votes = sum(votes.values())

        # Find winner
        winner, winner_count = votes.most_common(1)[0]
        agreement_ratio = winner_count / total_votes

        # Check reliability
        is_reliable = agreement_ratio >= self.agreement_threshold

        # Average confidence from winning evaluations
        confidences = [
            e.get("confidence", 0.5)
            for e in evaluations
            if e.get("winner") == winner
        ]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.5

        # Get explanation from most confident winning evaluation
        winning_evals = [e for e in evaluations if e.get("winner") == winner]
        best_explanation = max(
            winning_evals,
            key=lambda e: e.get("confidence", 0)
        ).get("explanation", "No explanation provided")

        return EvaluationResult(
            winner=winner,
            confidence=avg_confidence,
            explanation=best_explanation,
            model_used=self.model,
            evaluation_count=len(evaluations),
            agreement_ratio=agreement_ratio,
            is_reliable=is_reliable,
        )

    def evaluate_diarization_boundaries(
        self,
        diarization_a: str,
        diarization_b: str,
        model_a_name: str,
        model_b_name: str,
        ground_truth_speaker_count: int = 0
    ) -> DiarizationEvaluationResult:
        """Evaluate which diarization has more natural speaker boundaries.

        Args:
            diarization_a: First diarization (formatted text with speaker labels)
            diarization_b: Second diarization
            model_a_name: Name of model that produced A
            model_b_name: Name of model that produced B
            ground_truth_speaker_count: Known true speaker count (0 if unknown)

        Returns:
            DiarizationEvaluationResult with winner and naturalness scores
        """
        logger.info(f"Evaluating diarization boundaries using {self.model}")

        # Load prompt template
        prompt_template = self._load_prompt("diarization_evaluate.txt")

        # Format prompt with ground truth
        ground_truth_str = (
            str(ground_truth_speaker_count) if ground_truth_speaker_count > 0
            else "Unknown"
        )
        prompt = prompt_template.format(
            model_a=model_a_name,
            model_b=model_b_name,
            diarization_a=diarization_a[:3000],
            diarization_b=diarization_b[:3000],
            ground_truth_speaker_count=ground_truth_str,
        )

        # Run multiple evaluations
        evaluations = []
        for i in range(self.evaluations_per_comparison):
            try:
                result = self._call_openai_diarization(prompt)
                evaluations.append(result)
            except Exception as e:
                logger.warning(f"Diarization evaluation {i+1} failed: {e}")

        if not evaluations:
            raise RuntimeError("All diarization evaluations failed")

        # Aggregate
        return self._aggregate_diarization_evaluations(evaluations)

    def _call_openai_diarization(self, prompt: str) -> Dict[str, Any]:
        """Call OpenAI API for diarization evaluation."""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert evaluator of speaker diarization quality. Always respond with valid JSON only."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3,
                max_tokens=800,
                response_format={"type": "json_object"},
            )

            content = response.choices[0].message.content
            return json.loads(content)

        except Exception as e:
            logger.error(f"OpenAI diarization API call failed: {e}")
            raise

    def _aggregate_diarization_evaluations(
        self,
        evaluations: List[Dict[str, Any]]
    ) -> DiarizationEvaluationResult:
        """Aggregate diarization evaluations."""
        if not evaluations:
            raise ValueError("No evaluations to aggregate")

        # Count votes
        votes = Counter(e.get("winner", "TIE") for e in evaluations)
        winner, _ = votes.most_common(1)[0]

        # Average metrics
        confidences = [e.get("confidence", 0.5) for e in evaluations]
        avg_confidence = sum(confidences) / len(confidences)

        # Get speaker count accuracy (majority vote per model)
        a_accurate = sum(
            1 for e in evaluations
            if e.get("speaker_count_accuracy", {}).get("A", False)
        ) > len(evaluations) / 2
        b_accurate = sum(
            1 for e in evaluations
            if e.get("speaker_count_accuracy", {}).get("B", False)
        ) > len(evaluations) / 2

        # Average boundary naturalness
        a_naturalness = [
            e.get("boundary_naturalness", {}).get("A", 5.0)
            for e in evaluations
        ]
        b_naturalness = [
            e.get("boundary_naturalness", {}).get("B", 5.0)
            for e in evaluations
        ]

        # Get best explanation
        best_eval = max(evaluations, key=lambda e: e.get("confidence", 0))

        return DiarizationEvaluationResult(
            winner=winner,
            confidence=avg_confidence,
            speaker_count_accuracy={"A": a_accurate, "B": b_accurate},
            boundary_naturalness={
                "A": sum(a_naturalness) / len(a_naturalness),
                "B": sum(b_naturalness) / len(b_naturalness),
            },
            explanation=best_eval.get("explanation", "No explanation"),
            model_used=self.model,
        )

    def format_segments_for_evaluation(
        self,
        segments: List[Dict[str, Any]]
    ) -> str:
        """Format transcript segments with speaker labels for evaluation.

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
