"""
State Manager - Save and resume benchmark state.

Enables resuming interrupted benchmarks with minimal data loss by
saving state after every operation.
"""

import json
from dataclasses import dataclass, asdict, field
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path


@dataclass
class BenchmarkState:
    """Persisted state for benchmark resume capability."""
    run_id: str
    started_at: str  # ISO format datetime
    last_updated: str  # ISO format datetime

    # Progress tracking
    total_samples: int
    completed_samples: int
    current_sample_id: Optional[str] = None
    current_engine: Optional[str] = None

    # Completed results (preserved on resume)
    transcription_results: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    diarization_results: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    genai_evaluations: List[dict] = field(default_factory=list)

    # Configuration used
    engines_to_test: List[str] = field(default_factory=list)
    sample_ids: List[str] = field(default_factory=list)
    evaluator_model: str = "gpt-5"

    @classmethod
    def from_dict(cls, data: dict) -> "BenchmarkState":
        """Create BenchmarkState from dictionary."""
        return cls(**data)

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)


class StateManager:
    """Save benchmark state frequently for resume capability."""

    STATE_DIR = "benchmarking/state"
    STATE_FILE_PREFIX = "benchmark_state_"

    def __init__(self, state_dir: Optional[str] = None):
        """Initialize the state manager.

        Args:
            state_dir: Directory to store state files
        """
        self.state_dir = Path(state_dir or self.STATE_DIR)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self._current_state: Optional[BenchmarkState] = None

    def initialize_run(
        self,
        run_id: str,
        total_samples: int,
        engines: List[str],
        sample_ids: List[str],
        evaluator_model: str = "gpt-4o"
    ) -> BenchmarkState:
        """Initialize a new benchmark run.

        Args:
            run_id: Unique identifier for this run
            total_samples: Total number of samples to process
            engines: List of engine names to test
            sample_ids: List of sample IDs to process
            evaluator_model: Model to use for GenAI evaluation

        Returns:
            Initialized BenchmarkState
        """
        now = datetime.now().isoformat()
        self._current_state = BenchmarkState(
            run_id=run_id,
            started_at=now,
            last_updated=now,
            total_samples=total_samples,
            completed_samples=0,
            engines_to_test=engines,
            sample_ids=sample_ids,
            evaluator_model=evaluator_model,
        )
        self.save(self._current_state)
        return self._current_state

    def add_transcription_result(
        self,
        engine_name: str,
        sample_id: str,
        result: Any
    ) -> None:
        """Add a transcription result to current state.

        Args:
            engine_name: Name of the transcription engine
            sample_id: ID of the sample processed
            result: TranscriptionBenchmarkResult (converted to dict)
        """
        if self._current_state is None:
            return  # No active state, skip silently

        if engine_name not in self._current_state.transcription_results:
            self._current_state.transcription_results[engine_name] = {}

        # Convert result to dict if it has a to_dict method or is a dataclass
        if hasattr(result, "to_dict"):
            result_dict = result.to_dict()
        elif hasattr(result, "__dataclass_fields__"):
            result_dict = asdict(result)
        else:
            result_dict = {"data": str(result)}

        self._current_state.transcription_results[engine_name][sample_id] = result_dict
        self._current_state.completed_samples += 1
        self._current_state.current_sample_id = sample_id
        self._current_state.current_engine = engine_name

    def add_diarization_result(
        self,
        engine_name: str,
        sample_id: str,
        result: Any
    ) -> None:
        """Add a diarization result to current state.

        Args:
            engine_name: Name of the diarization engine
            sample_id: ID of the sample processed
            result: DiarizationBenchmarkResult (converted to dict)
        """
        if self._current_state is None:
            return  # No active state, skip silently

        if engine_name not in self._current_state.diarization_results:
            self._current_state.diarization_results[engine_name] = {}

        # Convert result to dict if it has a to_dict method or is a dataclass
        if hasattr(result, "to_dict"):
            result_dict = result.to_dict()
        elif hasattr(result, "__dataclass_fields__"):
            result_dict = asdict(result)
        else:
            result_dict = {"data": str(result)}

        self._current_state.diarization_results[engine_name][sample_id] = result_dict
        self._current_state.completed_samples += 1
        self._current_state.current_sample_id = sample_id
        self._current_state.current_engine = engine_name

    def save_current(self) -> None:
        """Save current state to disk."""
        if self._current_state is not None:
            self.save(self._current_state)

    def get_current_state(self) -> Optional[BenchmarkState]:
        """Get the current benchmark state."""
        return self._current_state

    def set_current_state(self, state: BenchmarkState) -> None:
        """Set the current state (for resume)."""
        self._current_state = state

    def save(self, state: BenchmarkState) -> None:
        """Save state to JSON file. Called after EVERY sample completion."""
        state.last_updated = datetime.now().isoformat()
        state_file = self.state_dir / f"{self.STATE_FILE_PREFIX}{state.run_id}.json"

        with open(state_file, "w") as f:
            json.dump(state.to_dict(), f, indent=2)

    def load_latest(self) -> Optional[BenchmarkState]:
        """Load most recent incomplete state for resume."""
        state_files = sorted(
            self.state_dir.glob(f"{self.STATE_FILE_PREFIX}*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True
        )

        for state_file in state_files:
            try:
                with open(state_file) as f:
                    data = json.load(f)
                    state = BenchmarkState.from_dict(data)
                    # Check if incomplete
                    if state.completed_samples < state.total_samples:
                        return state
            except (json.JSONDecodeError, KeyError, TypeError):
                continue

        return None

    def load_by_id(self, run_id: str) -> Optional[BenchmarkState]:
        """Load state by run ID."""
        state_file = self.state_dir / f"{self.STATE_FILE_PREFIX}{run_id}.json"
        if not state_file.exists():
            return None

        with open(state_file) as f:
            data = json.load(f)
            return BenchmarkState.from_dict(data)

    def clear(self, run_id: str) -> None:
        """Clear state after successful completion."""
        state_file = self.state_dir / f"{self.STATE_FILE_PREFIX}{run_id}.json"
        if state_file.exists():
            state_file.unlink()

    def list_incomplete(self) -> List[BenchmarkState]:
        """List all incomplete benchmark runs."""
        incomplete = []
        for state_file in self.state_dir.glob(f"{self.STATE_FILE_PREFIX}*.json"):
            try:
                with open(state_file) as f:
                    data = json.load(f)
                    state = BenchmarkState.from_dict(data)
                    if state.completed_samples < state.total_samples:
                        incomplete.append(state)
            except (json.JSONDecodeError, KeyError, TypeError):
                continue
        return incomplete
