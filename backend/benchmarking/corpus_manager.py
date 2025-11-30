"""
Corpus Manager - Manage benchmark test data.

Handles downloading public datasets (VoxPopuli, L2 ARCTIC) and
selecting diverse existing conversations for benchmarking.
"""

from dataclasses import dataclass
from typing import List, Optional, Iterator
from pathlib import Path


@dataclass
class BenchmarkSample:
    """Represents a single benchmark sample."""
    id: str
    audio_path: str
    reference_transcript: Optional[str]  # Ground truth (for WER calculation)
    source: str  # "voxpopuli" | "l2_arctic" | "existing_conversation"
    metadata: dict  # speaker_count, duration, named_speakers, etc.


class CorpusManager:
    """Manages benchmark test data from various sources."""

    def __init__(self, data_dir: str = "benchmarking/data"):
        """Initialize the corpus manager.

        Args:
            data_dir: Directory to store downloaded datasets
        """
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def download_voxpopuli_samples(self, num_samples: int = 10) -> List[BenchmarkSample]:
        """Download VoxPopuli samples with non-native English speakers.

        Falls back to L2 ARCTIC if VoxPopuli is unavailable.
        """
        # TODO: Implement in Week 1
        raise NotImplementedError("Will be implemented in Task 1.5")

    def select_diverse_conversations(
        self,
        num_samples: int = 10,
        require_named_speakers: bool = True
    ) -> List[BenchmarkSample]:
        """Select diverse existing conversations for benchmarking.

        Selection criteria:
        - Different speaker counts
        - Various durations
        - Date range diversity
        - Must have manually-named speakers (for diarization ground truth)
        """
        # TODO: Implement in Week 1
        raise NotImplementedError("Will be implemented in Task 1.5")

    def get_all_samples(self, sample_size: int = 10) -> List[BenchmarkSample]:
        """Get all benchmark samples from all sources."""
        samples = []
        # Add public dataset samples
        samples.extend(self.download_voxpopuli_samples(num_samples=sample_size // 2))
        # Add existing conversation samples
        samples.extend(self.select_diverse_conversations(num_samples=sample_size // 2))
        return samples

    def iterate_samples(self, samples: List[BenchmarkSample]) -> Iterator[BenchmarkSample]:
        """Iterate over samples one at a time."""
        for sample in samples:
            yield sample
