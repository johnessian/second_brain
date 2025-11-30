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

from backend.benchmarking.model_detector import ModelDetector
from backend.benchmarking.corpus_manager import CorpusManager
from backend.benchmarking.state_manager import StateManager
from backend.benchmarking.transcription_benchmark import TranscriptionBenchmark
from backend.benchmarking.diarization_benchmark import DiarizationBenchmark
from backend.benchmarking.genai_evaluator import GenAIEvaluator
from backend.benchmarking.results_reporter import ResultsReporter
from backend.benchmarking.migrator import SimpleMigrator, ComplexMigrationReporter

__all__ = [
    "ModelDetector",
    "CorpusManager",
    "StateManager",
    "TranscriptionBenchmark",
    "DiarizationBenchmark",
    "GenAIEvaluator",
    "ResultsReporter",
    "SimpleMigrator",
    "ComplexMigrationReporter",
]

__version__ = "0.1.0"
