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
    ProductionMigrator,
    ComplexMigrationReporter,
    MigrationResult,
    MigrationStatus,
)

# Phase 14.5 modules
from backend.benchmarking.isolated_env_manager import (
    IsolatedEnvironmentManager,
    EnvironmentInfo,
    UPGRADEABLE_COMPONENTS,
)
from backend.benchmarking.cross_venv_runner import (
    CrossVenvBenchmarkRunner,
    SubprocessBenchmarkResult,
)
from backend.benchmarking.benchmark_comparator import (
    BenchmarkComparator,
    ComparisonResult,
    MetricComparison,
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
    "ProductionMigrator",
    "ComplexMigrationReporter",
    "MigrationResult",
    "MigrationStatus",
    # Phase 14.5
    "IsolatedEnvironmentManager",
    "EnvironmentInfo",
    "UPGRADEABLE_COMPONENTS",
    "CrossVenvBenchmarkRunner",
    "SubprocessBenchmarkResult",
    "BenchmarkComparator",
    "ComparisonResult",
    "MetricComparison",
]

__version__ = "0.2.0"  # Phase 14.5
