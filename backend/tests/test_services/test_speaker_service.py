"""
Unit tests for SpeakerService.

Tests all speaker operations including:
- Speaker renaming
- Speaker deletion with segments
- Speaker merging
- Get or create with caching
"""
import pytest
from backend.services.speaker_service import SpeakerService
from backend.models import Conversation, Speaker, TranscriptSegment


class TestSpeakerService:
    """Test suite for SpeakerService."""

    @pytest.fixture
    def speaker_service(self, test_db):
        """Create SpeakerService instance with test database."""
        return SpeakerService(test_db)

    @pytest.fixture
    def sample_conversation(self, test_db):
        """Create a sample conversation for testing."""
        conversation = Conversation(
            title="Test Conversation",
            original_filename="test.mp3",
            file_path="/test/path.mp3"
        )
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)
        return conversation

    @pytest.fixture
    def sample_speakers(self, test_db, sample_conversation):
        """Create sample speakers for testing."""
        speaker1 = Speaker(
            original_name="SPEAKER_00",
            friendly_name="Speaker 1",
            conversation_id=sample_conversation.id
        )
        speaker2 = Speaker(
            original_name="SPEAKER_01",
            friendly_name="Speaker 2",
            conversation_id=sample_conversation.id
        )
        test_db.add(speaker1)
        test_db.add(speaker2)
        test_db.commit()
        test_db.refresh(speaker1)
        test_db.refresh(speaker2)
        return [speaker1, speaker2]

    def test_rename_speaker_success(self, speaker_service, test_db, sample_conversation, sample_speakers):
        """Test successfully renaming a speaker."""
        speaker = sample_speakers[0]
        new_name = "Alice"

        result = speaker_service.rename_speaker(
            sample_conversation.id,
            speaker.original_name,
            new_name
        )

        assert result is not None
        assert result.id == speaker.id
        assert result.friendly_name == new_name
        assert result.original_name == speaker.original_name  # Original name unchanged

        # Verify in database
        db_speaker = test_db.query(Speaker).filter(Speaker.id == speaker.id).first()
        assert db_speaker.friendly_name == new_name

    def test_rename_speaker_not_found(self, speaker_service, sample_conversation):
        """Test renaming a non-existent speaker returns None."""
        result = speaker_service.rename_speaker(
            sample_conversation.id,
            "NONEXISTENT",
            "Alice"
        )

        assert result is None

    def test_rename_speaker_wrong_conversation(self, speaker_service, test_db, sample_speakers):
        """Test renaming speaker in wrong conversation returns None."""
        speaker = sample_speakers[0]
        wrong_conversation_id = 99999

        result = speaker_service.rename_speaker(
            wrong_conversation_id,
            speaker.original_name,
            "Alice"
        )

        assert result is None

    def test_delete_speaker_success(self, speaker_service, test_db, sample_conversation, sample_speakers):
        """Test successfully deleting a speaker."""
        speaker = sample_speakers[0]

        result = speaker_service.delete_speaker(sample_conversation.id, speaker.id)

        assert result is True

        # Verify speaker is deleted
        db_speaker = test_db.query(Speaker).filter(Speaker.id == speaker.id).first()
        assert db_speaker is None

    def test_delete_speaker_not_found(self, speaker_service, sample_conversation):
        """Test deleting non-existent speaker returns False."""
        result = speaker_service.delete_speaker(sample_conversation.id, 99999)
        assert result is False

    def test_delete_speaker_wrong_conversation(self, speaker_service, sample_speakers):
        """Test deleting speaker in wrong conversation returns False."""
        speaker = sample_speakers[0]
        wrong_conversation_id = 99999

        result = speaker_service.delete_speaker(wrong_conversation_id, speaker.id)

        assert result is False

    def test_delete_speaker_with_segments(self, speaker_service, test_db, sample_conversation, sample_speakers):
        """Test deleting a speaker also deletes their segments."""
        speaker = sample_speakers[0]

        # Create segments for this speaker
        segment1 = TranscriptSegment(
            conversation_id=sample_conversation.id,
            speaker_id=speaker.id,
            start_time="0.0",
            end_time="5.0",
            text="Test segment 1"
        )
        segment2 = TranscriptSegment(
            conversation_id=sample_conversation.id,
            speaker_id=speaker.id,
            start_time="5.0",
            end_time="10.0",
            text="Test segment 2"
        )
        test_db.add(segment1)
        test_db.add(segment2)
        test_db.commit()

        # Delete speaker
        result = speaker_service.delete_speaker(sample_conversation.id, speaker.id)

        assert result is True

        # Verify speaker is deleted
        db_speaker = test_db.query(Speaker).filter(Speaker.id == speaker.id).first()
        assert db_speaker is None

        # Verify segments are deleted
        segments = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == speaker.id
        ).all()
        assert len(segments) == 0

    def test_merge_speakers_success(self, speaker_service, test_db, sample_conversation, sample_speakers):
        """Test successfully merging two speakers."""
        source_speaker = sample_speakers[0]
        target_speaker = sample_speakers[1]

        # Create segments for source speaker
        segment1 = TranscriptSegment(
            conversation_id=sample_conversation.id,
            speaker_id=source_speaker.id,
            start_time="0.0",
            end_time="5.0",
            text="Source segment 1"
        )
        segment2 = TranscriptSegment(
            conversation_id=sample_conversation.id,
            speaker_id=source_speaker.id,
            start_time="5.0",
            end_time="10.0",
            text="Source segment 2"
        )
        test_db.add(segment1)
        test_db.add(segment2)
        test_db.commit()

        # Merge speakers
        result = speaker_service.merge_speakers(
            sample_conversation.id,
            source_speaker.id,
            target_speaker.id
        )

        assert result is True

        # Verify source speaker is deleted
        db_source = test_db.query(Speaker).filter(Speaker.id == source_speaker.id).first()
        assert db_source is None

        # Verify target speaker still exists
        db_target = test_db.query(Speaker).filter(Speaker.id == target_speaker.id).first()
        assert db_target is not None

        # Verify segments are reassigned
        segments = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.conversation_id == sample_conversation.id
        ).all()
        assert len(segments) == 2
        for segment in segments:
            assert segment.speaker_id == target_speaker.id

    def test_merge_speakers_source_not_found(self, speaker_service, sample_conversation, sample_speakers):
        """Test merging with non-existent source speaker returns False."""
        target_speaker = sample_speakers[0]

        result = speaker_service.merge_speakers(
            sample_conversation.id,
            99999,  # Non-existent source
            target_speaker.id
        )

        assert result is False

    def test_merge_speakers_target_not_found(self, speaker_service, sample_conversation, sample_speakers):
        """Test merging with non-existent target speaker returns False."""
        source_speaker = sample_speakers[0]

        result = speaker_service.merge_speakers(
            sample_conversation.id,
            source_speaker.id,
            99999  # Non-existent target
        )

        assert result is False

    def test_merge_speakers_wrong_conversation(self, speaker_service, sample_speakers):
        """Test merging speakers in wrong conversation returns False."""
        source_speaker = sample_speakers[0]
        target_speaker = sample_speakers[1]
        wrong_conversation_id = 99999

        result = speaker_service.merge_speakers(
            wrong_conversation_id,
            source_speaker.id,
            target_speaker.id
        )

        assert result is False

    def test_get_or_create_speaker_creates_new(self, speaker_service, test_db, sample_conversation):
        """Test creating a new speaker."""
        cache = {}
        speaker_name = "SPEAKER_NEW"

        result = speaker_service.get_or_create_speaker(
            sample_conversation.id,
            speaker_name,
            cache
        )

        assert result is not None
        assert result.original_name == speaker_name
        assert result.friendly_name == speaker_name
        assert result.conversation_id == sample_conversation.id
        assert speaker_name in cache
        assert cache[speaker_name] == result

    def test_get_or_create_speaker_gets_existing(self, speaker_service, test_db, sample_conversation, sample_speakers):
        """Test getting an existing speaker."""
        cache = {}
        existing_speaker = sample_speakers[0]

        result = speaker_service.get_or_create_speaker(
            sample_conversation.id,
            existing_speaker.original_name,
            cache
        )

        assert result is not None
        assert result.id == existing_speaker.id
        assert result.original_name == existing_speaker.original_name
        assert existing_speaker.original_name in cache
        assert cache[existing_speaker.original_name] == result

    def test_get_or_create_speaker_uses_cache(self, speaker_service, test_db, sample_conversation, sample_speakers):
        """Test that cache is used to avoid duplicate queries."""
        existing_speaker = sample_speakers[0]
        cache = {existing_speaker.original_name: existing_speaker}

        # This should use cache, not query database
        result = speaker_service.get_or_create_speaker(
            sample_conversation.id,
            existing_speaker.original_name,
            cache
        )

        assert result == existing_speaker
        assert result is existing_speaker  # Same object from cache

    def test_get_or_create_multiple_speakers(self, speaker_service, test_db, sample_conversation):
        """Test creating multiple speakers with shared cache."""
        cache = {}
        speaker_names = ["SPEAKER_A", "SPEAKER_B", "SPEAKER_C"]

        speakers = []
        for name in speaker_names:
            speaker = speaker_service.get_or_create_speaker(
                sample_conversation.id,
                name,
                cache
            )
            speakers.append(speaker)

        # Verify all speakers are in cache
        assert len(cache) == 3
        for name, speaker in zip(speaker_names, speakers):
            assert name in cache
            assert cache[name] == speaker

        # Verify calling again uses cache
        for name, original_speaker in zip(speaker_names, speakers):
            cached_speaker = speaker_service.get_or_create_speaker(
                sample_conversation.id,
                name,
                cache
            )
            assert cached_speaker is original_speaker

    def test_rename_multiple_times(self, speaker_service, test_db, sample_conversation, sample_speakers):
        """Test renaming the same speaker multiple times."""
        speaker = sample_speakers[0]

        # First rename
        result1 = speaker_service.rename_speaker(
            sample_conversation.id,
            speaker.original_name,
            "Alice"
        )
        assert result1.friendly_name == "Alice"

        # Second rename
        result2 = speaker_service.rename_speaker(
            sample_conversation.id,
            speaker.original_name,
            "Bob"
        )
        assert result2.friendly_name == "Bob"
        assert result2.id == speaker.id

        # Verify in database
        db_speaker = test_db.query(Speaker).filter(Speaker.id == speaker.id).first()
        assert db_speaker.friendly_name == "Bob"
