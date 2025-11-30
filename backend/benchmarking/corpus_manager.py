"""
Corpus Manager - Manage benchmark test data.

Handles downloading public datasets (VoxPopuli, L2 ARCTIC) and
selecting diverse existing conversations for benchmarking.
"""

import logging
import random
import urllib.request
import json
from dataclasses import dataclass, field
from typing import List, Optional, Iterator, Dict, Any
from pathlib import Path

from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.database import SessionLocal
from backend.models import Conversation, Speaker, TranscriptSegment

logger = logging.getLogger(__name__)


@dataclass
class BenchmarkSample:
    """Represents a single benchmark sample."""
    id: str
    audio_path: str
    reference_transcript: Optional[str]  # Ground truth (for WER calculation)
    source: str  # "voxpopuli" | "l2_arctic" | "existing_conversation"
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        return f"BenchmarkSample({self.id}, source={self.source})"


class CorpusManager:
    """Manages benchmark test data from various sources."""

    # VoxPopuli sample URLs (EU Parliament, non-native English)
    # Using the 1000-hour subset from HuggingFace
    VOXPOPULI_HF_DATASET = "facebook/voxpopuli"

    # L2 ARCTIC fallback (24 non-native speakers)
    L2_ARCTIC_BASE_URL = "https://psi.engr.tamu.edu/l2-arctic-corpus/"

    def __init__(self, data_dir: str = "benchmarking/data"):
        """Initialize the corpus manager.

        Args:
            data_dir: Directory to store downloaded datasets
        """
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def download_voxpopuli_samples(self, num_samples: int = 10) -> List[BenchmarkSample]:
        """Download VoxPopuli samples with non-native English speakers.

        Note: VoxPopuli is a large dataset. For benchmarking, we download
        a small subset. Falls back to L2 ARCTIC if VoxPopuli is unavailable.

        Args:
            num_samples: Number of samples to download

        Returns:
            List of BenchmarkSample from VoxPopuli (or L2 ARCTIC fallback)
        """
        logger.info(f"Attempting to download {num_samples} VoxPopuli samples...")

        samples = []
        voxpopuli_dir = self.data_dir / "voxpopuli"
        voxpopuli_dir.mkdir(exist_ok=True)

        try:
            # Check if we have cached samples
            cached_samples = self._load_cached_samples(voxpopuli_dir)
            if len(cached_samples) >= num_samples:
                logger.info(f"Using {num_samples} cached VoxPopuli samples")
                return cached_samples[:num_samples]

            # Try to download from HuggingFace
            samples = self._download_from_huggingface(
                voxpopuli_dir, num_samples
            )

            if samples:
                return samples

        except Exception as e:
            logger.warning(f"VoxPopuli download failed: {e}")

        # Fallback to L2 ARCTIC
        logger.info("Falling back to L2 ARCTIC dataset...")
        return self._download_l2_arctic_samples(num_samples)

    def _download_from_huggingface(
        self, target_dir: Path, num_samples: int
    ) -> List[BenchmarkSample]:
        """Download samples from HuggingFace datasets.

        Note: Requires datasets library. Falls back gracefully if unavailable.
        """
        samples = []

        try:
            from datasets import load_dataset

            logger.info("Loading VoxPopuli dataset from HuggingFace...")

            # Load a small streaming sample to avoid downloading entire dataset
            dataset = load_dataset(
                "facebook/voxpopuli",
                "en",  # English subset
                split="test",
                streaming=True,
                trust_remote_code=True,
            )

            count = 0
            for item in dataset:
                if count >= num_samples:
                    break

                # Save audio file
                sample_id = f"voxpopuli_{count:04d}"
                audio_path = target_dir / f"{sample_id}.wav"

                # The dataset provides audio as a dict with 'array' and 'sampling_rate'
                audio_data = item.get("audio", {})
                if audio_data and "path" in audio_data:
                    # Audio file is already on disk
                    audio_path = Path(audio_data["path"])
                elif audio_data and "array" in audio_data:
                    # Save audio array to file
                    self._save_audio_array(
                        audio_data["array"],
                        audio_data.get("sampling_rate", 16000),
                        audio_path
                    )

                # Get transcript
                transcript = item.get("normalized_text", item.get("raw_text", ""))

                sample = BenchmarkSample(
                    id=sample_id,
                    audio_path=str(audio_path),
                    reference_transcript=transcript,
                    source="voxpopuli",
                    metadata={
                        "language": "en",
                        "speaker_id": item.get("speaker_id"),
                        "duration": item.get("audio", {}).get("duration"),
                    }
                )
                samples.append(sample)
                count += 1

            # Cache sample metadata
            self._cache_samples(target_dir, samples)

            logger.info(f"Downloaded {len(samples)} VoxPopuli samples")

        except ImportError:
            logger.warning("datasets library not installed. Skipping HuggingFace download.")
        except Exception as e:
            logger.warning(f"HuggingFace download failed: {e}")

        return samples

    def _save_audio_array(self, array, sample_rate: int, path: Path) -> None:
        """Save audio array to WAV file."""
        try:
            import soundfile as sf
            import numpy as np
            sf.write(str(path), np.array(array), sample_rate)
        except ImportError:
            logger.warning("soundfile not available for audio saving")

    def _download_l2_arctic_samples(self, num_samples: int) -> List[BenchmarkSample]:
        """Download samples from L2 ARCTIC dataset.

        L2 ARCTIC contains recordings from 24 non-native English speakers
        from 6 different first languages.
        """
        samples = []
        l2_dir = self.data_dir / "l2_arctic"
        l2_dir.mkdir(exist_ok=True)

        # Check for cached samples first
        cached = self._load_cached_samples(l2_dir)
        if len(cached) >= num_samples:
            logger.info(f"Using {num_samples} cached L2 ARCTIC samples")
            return cached[:num_samples]

        logger.info(f"L2 ARCTIC download not implemented - using placeholder samples")
        # For now, return placeholder indicating samples need to be downloaded
        # L2 ARCTIC requires registration, so we'll use existing conversations

        return samples

    def _load_cached_samples(self, cache_dir: Path) -> List[BenchmarkSample]:
        """Load cached sample metadata from a directory."""
        cache_file = cache_dir / "samples.json"
        if not cache_file.exists():
            return []

        try:
            with open(cache_file) as f:
                data = json.load(f)
                return [
                    BenchmarkSample(
                        id=s["id"],
                        audio_path=s["audio_path"],
                        reference_transcript=s.get("reference_transcript"),
                        source=s["source"],
                        metadata=s.get("metadata", {}),
                    )
                    for s in data
                    if Path(s["audio_path"]).exists()
                ]
        except Exception as e:
            logger.warning(f"Failed to load cached samples: {e}")
            return []

    def _cache_samples(self, cache_dir: Path, samples: List[BenchmarkSample]) -> None:
        """Cache sample metadata to JSON file."""
        cache_file = cache_dir / "samples.json"
        try:
            data = [
                {
                    "id": s.id,
                    "audio_path": s.audio_path,
                    "reference_transcript": s.reference_transcript,
                    "source": s.source,
                    "metadata": s.metadata,
                }
                for s in samples
            ]
            with open(cache_file, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.warning(f"Failed to cache samples: {e}")

    def select_diverse_conversations(
        self,
        num_samples: int = 10,
        require_named_speakers: bool = True,
        db: Optional[Session] = None
    ) -> List[BenchmarkSample]:
        """Select diverse existing conversations for benchmarking.

        Selection criteria:
        - Different speaker counts (for diarization evaluation)
        - Various durations
        - Must have audio files available
        - Optionally require manually-named speakers (for diarization ground truth)

        Args:
            num_samples: Number of samples to select
            require_named_speakers: If True, only select conversations where
                speakers have been manually renamed (friendly_name != original_name)
            db: Optional database session (creates one if not provided)

        Returns:
            List of BenchmarkSample from existing conversations
        """
        should_close = False
        if db is None:
            db = SessionLocal()
            should_close = True

        try:
            samples = []

            # Query conversations with required data
            query = db.query(Conversation).filter(
                Conversation.file_path.isnot(None)
            )

            # Get all matching conversations
            conversations = query.all()

            # Filter and score conversations
            scored_conversations = []
            for conv in conversations:
                score_info = self._score_conversation(conv, require_named_speakers)
                if score_info["valid"]:
                    scored_conversations.append((conv, score_info))

            if not scored_conversations:
                logger.warning("No valid conversations found for benchmarking")
                return []

            # Select diverse samples
            selected = self._select_diverse(
                scored_conversations, num_samples
            )

            # Convert to BenchmarkSamples
            for conv, info in selected:
                # Build reference transcript from segments
                segments = db.query(TranscriptSegment).filter(
                    TranscriptSegment.conversation_id == conv.id
                ).order_by(TranscriptSegment.start_time).all()

                reference_transcript = " ".join(
                    seg.text for seg in segments if seg.text
                )

                sample = BenchmarkSample(
                    id=f"conv_{conv.id}",
                    audio_path=conv.file_path,
                    reference_transcript=reference_transcript,
                    source="existing_conversation",
                    metadata={
                        "conversation_id": conv.id,
                        "title": conv.title,
                        "speaker_count": info["speaker_count"],
                        "named_speakers": info["named_speakers"],
                        "segment_count": info["segment_count"],
                        "has_ground_truth": True,
                    }
                )
                samples.append(sample)

            logger.info(
                f"Selected {len(samples)} existing conversations for benchmarking"
            )
            return samples

        finally:
            if should_close:
                db.close()

    def _score_conversation(
        self, conv: Conversation, require_named: bool
    ) -> Dict[str, Any]:
        """Score a conversation for benchmarking suitability.

        Returns dict with scoring info and validity flag.
        """
        result = {
            "valid": False,
            "speaker_count": 0,
            "named_speakers": 0,
            "segment_count": 0,
            "diversity_score": 0,
        }

        # Check audio file exists
        if not conv.file_path or not Path(conv.file_path).exists():
            return result

        # Count speakers and named speakers
        speakers = conv.speakers or []
        result["speaker_count"] = len(speakers)

        named = sum(
            1 for s in speakers
            if s.friendly_name and s.friendly_name != s.original_name
        )
        result["named_speakers"] = named

        # Check named speakers requirement
        if require_named and named == 0:
            return result

        # Count segments
        segments = conv.transcript_segments or []
        result["segment_count"] = len(segments)

        if result["segment_count"] < 5:  # Too short
            return result

        # Calculate diversity score
        # Prefer conversations with 2-5 speakers (common in real use)
        if 2 <= result["speaker_count"] <= 5:
            result["diversity_score"] += 10
        elif result["speaker_count"] == 1:
            result["diversity_score"] += 5  # Monologues still useful

        # Prefer conversations with more named speakers
        result["diversity_score"] += named * 2

        # Prefer medium-length conversations
        if 50 <= result["segment_count"] <= 500:
            result["diversity_score"] += 5

        result["valid"] = True
        return result

    def _select_diverse(
        self,
        scored: List[tuple],
        num_samples: int
    ) -> List[tuple]:
        """Select diverse samples from scored conversations.

        Ensures variety in speaker counts and other characteristics.
        """
        if len(scored) <= num_samples:
            return scored

        # Group by speaker count
        by_speaker_count: Dict[int, List[tuple]] = {}
        for item in scored:
            count = item[1]["speaker_count"]
            if count not in by_speaker_count:
                by_speaker_count[count] = []
            by_speaker_count[count].append(item)

        selected = []
        speaker_counts = list(by_speaker_count.keys())

        # Round-robin selection from different speaker counts
        idx = 0
        while len(selected) < num_samples:
            count = speaker_counts[idx % len(speaker_counts)]
            if by_speaker_count[count]:
                # Select highest scoring from this group
                by_speaker_count[count].sort(
                    key=lambda x: x[1]["diversity_score"], reverse=True
                )
                selected.append(by_speaker_count[count].pop(0))
            idx += 1

            # Break if all groups exhausted
            if all(len(v) == 0 for v in by_speaker_count.values()):
                break

        return selected

    def get_all_samples(
        self,
        sample_size: int = 10,
        include_public: bool = True,
        include_existing: bool = True
    ) -> List[BenchmarkSample]:
        """Get all benchmark samples from all sources.

        Args:
            sample_size: Total number of samples to retrieve
            include_public: Include public datasets (VoxPopuli/L2 ARCTIC)
            include_existing: Include existing conversations

        Returns:
            Combined list of samples from all sources
        """
        samples = []

        if include_public and include_existing:
            # Split samples between sources
            public_count = sample_size // 2
            existing_count = sample_size - public_count

            samples.extend(self.download_voxpopuli_samples(num_samples=public_count))
            samples.extend(self.select_diverse_conversations(num_samples=existing_count))

        elif include_public:
            samples.extend(self.download_voxpopuli_samples(num_samples=sample_size))

        elif include_existing:
            samples.extend(self.select_diverse_conversations(num_samples=sample_size))

        logger.info(f"Total benchmark samples: {len(samples)}")
        return samples

    def iterate_samples(self, samples: List[BenchmarkSample]) -> Iterator[BenchmarkSample]:
        """Iterate over samples one at a time.

        Yields samples for processing, useful for progress tracking.
        """
        for sample in samples:
            yield sample

    def get_sample_summary(self, samples: List[BenchmarkSample]) -> str:
        """Get a summary of the benchmark samples.

        Returns:
            Human-readable summary of the sample set
        """
        if not samples:
            return "No samples available"

        # Group by source
        by_source: Dict[str, List[BenchmarkSample]] = {}
        for s in samples:
            if s.source not in by_source:
                by_source[s.source] = []
            by_source[s.source].append(s)

        lines = []
        lines.append(f"Total samples: {len(samples)}")
        lines.append("")

        for source, source_samples in by_source.items():
            lines.append(f"{source}: {len(source_samples)} samples")

            if source == "existing_conversation":
                # Show speaker count distribution
                speaker_counts = [
                    s.metadata.get("speaker_count", 0) for s in source_samples
                ]
                if speaker_counts:
                    lines.append(f"  Speaker counts: {min(speaker_counts)}-{max(speaker_counts)}")

                named = sum(
                    1 for s in source_samples
                    if s.metadata.get("named_speakers", 0) > 0
                )
                lines.append(f"  With named speakers: {named}")

        return "\n".join(lines)


# CLI helper for testing
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    manager = CorpusManager()

    print("\n=== Testing Corpus Manager ===\n")

    # Test existing conversation selection
    print("Selecting diverse conversations...")
    samples = manager.select_diverse_conversations(num_samples=5)

    print(f"\nFound {len(samples)} samples:")
    for sample in samples:
        print(f"  - {sample.id}: {sample.metadata.get('title', 'No title')}")
        print(f"    Speakers: {sample.metadata.get('speaker_count', 'unknown')}")
        print(f"    Named: {sample.metadata.get('named_speakers', 0)}")
        print()

    print("\n" + manager.get_sample_summary(samples))
