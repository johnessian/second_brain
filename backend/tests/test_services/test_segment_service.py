"""
Unit tests for SegmentService.

Tests all segment operations including:
- Segment reassignment to different speakers
- Segment deletion
"""
import pytest
from backend.services.segment_service import SegmentService
from backend.models import Conversation, Speaker, TranscriptSegment


class TestSegmentService:
    """Test suite for SegmentService."""

    @pytest.fixture
    def segment_service(self, test_db):
        """Create SegmentService instance with test database."""
        return SegmentService(test_db)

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

    @pytest.fixture
    def sample_segments(self, test_db, sample_conversation, sample_speakers):
        """Create sample segments for testing."""
        segment1 = TranscriptSegment(
            conversation_id=sample_conversation.id,
            speaker_id=sample_speakers[0].id,
            start_time="0.0",
            end_time="5.0",
            text="First segment"
        )
        segment2 = TranscriptSegment(
            conversation_id=sample_conversation.id,
            speaker_id=sample_speakers[0].id,
            start_time="5.0",
            end_time="10.0",
            text="Second segment"
        )
        segment3 = TranscriptSegment(
            conversation_id=sample_conversation.id,
            speaker_id=sample_speakers[1].id,
            start_time="10.0",
            end_time="15.0",
            text="Third segment"
        )
        test_db.add(segment1)
        test_db.add(segment2)
        test_db.add(segment3)
        test_db.commit()
        test_db.refresh(segment1)
        test_db.refresh(segment2)
        test_db.refresh(segment3)
        return [segment1, segment2, segment3]

    def test_reassign_segment_success(self, segment_service, test_db, sample_conversation, sample_speakers, sample_segments):
        """Test successfully reassigning a segment to a different speaker."""
        segment = sample_segments[0]
        old_speaker_id = segment.speaker_id
        new_speaker = sample_speakers[1]

        result = segment_service.reassign_segment(
            sample_conversation.id,
            segment.id,
            new_speaker.id
        )

        assert result is not None
        assert result.id == segment.id
        assert result.speaker_id == new_speaker.id
        assert result.speaker_id != old_speaker_id

        # Verify in database
        db_segment = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.id == segment.id
        ).first()
        assert db_segment.speaker_id == new_speaker.id

    def test_reassign_segment_not_found(self, segment_service, sample_conversation, sample_speakers):
        """Test reassigning non-existent segment returns None."""
        result = segment_service.reassign_segment(
            sample_conversation.id,
            99999,
            sample_speakers[0].id
        )

        assert result is None

    def test_reassign_segment_wrong_conversation(self, segment_service, sample_speakers, sample_segments):
        """Test reassigning segment in wrong conversation returns None."""
        segment = sample_segments[0]
        wrong_conversation_id = 99999

        result = segment_service.reassign_segment(
            wrong_conversation_id,
            segment.id,
            sample_speakers[1].id
        )

        assert result is None

    def test_reassign_segment_speaker_not_found(self, segment_service, sample_conversation, sample_segments):
        """Test reassigning to non-existent speaker returns None."""
        segment = sample_segments[0]

        result = segment_service.reassign_segment(
            sample_conversation.id,
            segment.id,
            99999  # Non-existent speaker
        )

        assert result is None

    def test_reassign_segment_speaker_wrong_conversation(self, segment_service, test_db, sample_conversation, sample_segments):
        """Test reassigning to speaker from different conversation returns None."""
        segment = sample_segments[0]

        # Create a different conversation with its own speaker
        other_conversation = Conversation(
            title="Other Conversation",
            original_filename="other.mp3",
            file_path="/other/path.mp3"
        )
        test_db.add(other_conversation)
        test_db.commit()
        test_db.refresh(other_conversation)

        other_speaker = Speaker(
            original_name="OTHER_SPEAKER",
            friendly_name="Other Speaker",
            conversation_id=other_conversation.id
        )
        test_db.add(other_speaker)
        test_db.commit()
        test_db.refresh(other_speaker)

        # Try to reassign segment to speaker from different conversation
        result = segment_service.reassign_segment(
            sample_conversation.id,
            segment.id,
            other_speaker.id
        )

        assert result is None

    def test_reassign_multiple_segments_to_same_speaker(self, segment_service, test_db, sample_conversation, sample_speakers, sample_segments):
        """Test reassigning multiple segments to the same speaker."""
        target_speaker = sample_speakers[1]
        segment1 = sample_segments[0]
        segment2 = sample_segments[1]

        # Reassign first segment
        result1 = segment_service.reassign_segment(
            sample_conversation.id,
            segment1.id,
            target_speaker.id
        )

        # Reassign second segment
        result2 = segment_service.reassign_segment(
            sample_conversation.id,
            segment2.id,
            target_speaker.id
        )

        assert result1 is not None
        assert result2 is not None
        assert result1.speaker_id == target_speaker.id
        assert result2.speaker_id == target_speaker.id

        # Verify in database
        segments = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.conversation_id == sample_conversation.id,
            TranscriptSegment.speaker_id == target_speaker.id
        ).all()
        assert len(segments) == 3  # Original 1 + 2 reassigned

    def test_delete_segment_success(self, segment_service, test_db, sample_conversation, sample_segments):
        """Test successfully deleting a segment."""
        segment = sample_segments[0]

        result = segment_service.delete_segment(sample_conversation.id, segment.id)

        assert result is True

        # Verify segment is deleted
        db_segment = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.id == segment.id
        ).first()
        assert db_segment is None

    def test_delete_segment_not_found(self, segment_service, sample_conversation):
        """Test deleting non-existent segment returns False."""
        result = segment_service.delete_segment(sample_conversation.id, 99999)
        assert result is False

    def test_delete_segment_wrong_conversation(self, segment_service, sample_segments):
        """Test deleting segment in wrong conversation returns False."""
        segment = sample_segments[0]
        wrong_conversation_id = 99999

        result = segment_service.delete_segment(wrong_conversation_id, segment.id)

        assert result is False

    def test_delete_multiple_segments(self, segment_service, test_db, sample_conversation, sample_segments):
        """Test deleting multiple segments."""
        segment1 = sample_segments[0]
        segment2 = sample_segments[1]

        # Delete first segment
        result1 = segment_service.delete_segment(sample_conversation.id, segment1.id)
        assert result1 is True

        # Delete second segment
        result2 = segment_service.delete_segment(sample_conversation.id, segment2.id)
        assert result2 is True

        # Verify segments are deleted
        remaining = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.conversation_id == sample_conversation.id
        ).all()
        assert len(remaining) == 1  # Only segment3 remains
        assert remaining[0].id == sample_segments[2].id

    def test_reassign_then_delete_segment(self, segment_service, test_db, sample_conversation, sample_speakers, sample_segments):
        """Test reassigning a segment and then deleting it."""
        segment = sample_segments[0]
        new_speaker = sample_speakers[1]

        # Reassign segment
        reassign_result = segment_service.reassign_segment(
            sample_conversation.id,
            segment.id,
            new_speaker.id
        )
        assert reassign_result is not None
        assert reassign_result.speaker_id == new_speaker.id

        # Delete segment
        delete_result = segment_service.delete_segment(
            sample_conversation.id,
            segment.id
        )
        assert delete_result is True

        # Verify segment is deleted
        db_segment = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.id == segment.id
        ).first()
        assert db_segment is None

    def test_reassign_segment_to_same_speaker(self, segment_service, sample_conversation, sample_segments, sample_speakers):
        """Test reassigning a segment to its current speaker (no-op but valid)."""
        segment = sample_segments[0]
        current_speaker_id = segment.speaker_id

        result = segment_service.reassign_segment(
            sample_conversation.id,
            segment.id,
            current_speaker_id
        )

        assert result is not None
        assert result.speaker_id == current_speaker_id
