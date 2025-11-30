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
