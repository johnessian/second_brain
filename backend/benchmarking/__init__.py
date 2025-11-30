"""
Phase 14: Model Benchmarking & Evaluation System

This package provides tools for:
- Detecting new transcription and diarization model releases
- Benchmarking models using WER and GenAI evaluation
- Comparing model performance with natural language recommendations
- Managing model migrations (simple config changes only)

Usage:
    python scripts/benchmark_models.py --check-updates
    python scripts/benchmark_models.py --run
    python scripts/benchmark_models.py --resume
"""

# Week 1 modules (complete)
from backend.benchmarking.model_detector import ModelDetector
from backend.benchmarking.corpus_manager import CorpusManager
from backend.benchmarking.state_manager import StateManager

# Week 2 modules (complete)
from backend.benchmarking.transcription_benchmark import (
    TranscriptionBenchmark,
    TranscriptionBenchmarkResult,
    WERResult,
)
from backend.benchmarking.genai_evaluator import (
    GenAIEvaluator,
    EvaluationResult,
    DiarizationEvaluationResult,
)

# Week 3 modules (complete)
from backend.benchmarking.diarization_benchmark import (
    DiarizationBenchmark,
    DiarizationBenchmarkResult,
    SpeakerCountResult,
)

# Week 4 modules (complete)
from backend.benchmarking.results_reporter import (
    ResultsReporter,
    BenchmarkReport,
    TranscriptionRecommendation,
    DiarizationRecommendation,
    MigrationType,
)
from backend.benchmarking.migrator import (
    SimpleMigrator,
    ComplexMigrationReporter,
    MigrationResult,
    MigrationStatus,
)

__all__ = [
    # Week 1
    "ModelDetector",
    "CorpusManager",
    "StateManager",
    # Week 2
    "TranscriptionBenchmark",
    "TranscriptionBenchmarkResult",
    "WERResult",
    "GenAIEvaluator",
    "EvaluationResult",
    "DiarizationEvaluationResult",
    # Week 3
    "DiarizationBenchmark",
    "DiarizationBenchmarkResult",
    "SpeakerCountResult",
    # Week 4
    "ResultsReporter",
    "BenchmarkReport",
    "TranscriptionRecommendation",
    "DiarizationRecommendation",
    "MigrationType",
    "SimpleMigrator",
    "ComplexMigrationReporter",
    "MigrationResult",
    "MigrationStatus",
]

__version__ = "0.1.0"
