"""
Integration tests for error handling scenarios.

Tests how the system handles various error conditions:
- Missing files
- Invalid operations
- Constraint violations
- Cascade effects
"""
import pytest
import tempfile
from pathlib import Path

from backend.services.conversation_service import ConversationService
from backend.services.speaker_service import SpeakerService
from backend.services.segment_service import SegmentService
from backend.services.tag_service import TagService
from backend.services.file_service import FileService
from backend.models import Conversation, Speaker, TranscriptSegment, Tag


class TestMissingResourceErrors:
    """Test handling of operations on missing resources."""

    @pytest.fixture
    def services(self, test_db):
        """Create all required services."""
        return {
            'conversation': ConversationService(test_db),
            'speaker': SpeakerService(test_db),
            'segment': SegmentService(test_db),
            'tag': TagService(test_db)
        }

    def test_operations_on_nonexistent_conversation(self, services):
        """Test that operations on missing conversation ID fail gracefully."""
        nonexistent_id = 99999

        # Get conversation
        conversation = services['conversation'].get_by_id(nonexistent_id)
        assert conversation is None

        # Delete conversation
        deleted = services['conversation'].delete_conversation(nonexistent_id)
        assert deleted is False

        # Regenerate transcription
        regenerated = services['conversation'].regenerate_transcription(nonexistent_id)
        assert regenerated is None

    def test_operations_on_nonexistent_speaker(self, services, test_db):
        """Test speaker operations on missing speaker fail gracefully."""
        # Create a real conversation for valid conversation_id
        conversation = Conversation(title="Test", original_filename="test.mp3", file_path="/test.mp3")
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        nonexistent_speaker_id = 99999

        # Rename nonexistent speaker
        renamed = services['speaker'].rename_speaker(
            conversation.id,
            "NONEXISTENT",
            "NewName"
        )
        assert renamed is None

        # Delete nonexistent speaker
        deleted = services['speaker'].delete_speaker(conversation.id, nonexistent_speaker_id)
        assert deleted is False

        # Merge with nonexistent source
        speaker = Speaker(original_name="REAL", friendly_name="Real", conversation_id=conversation.id)
        test_db.add(speaker)
        test_db.commit()
        test_db.refresh(speaker)

        merged = services['speaker'].merge_speakers(
            conversation.id,
            nonexistent_speaker_id,
            speaker.id
        )
        assert merged is False

    def test_operations_on_nonexistent_segment(self, services, test_db):
        """Test segment operations on missing segment fail gracefully."""
        # Create conversation and speaker
        conversation = Conversation(title="Test", original_filename="test.mp3", file_path="/test.mp3")
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        speaker = Speaker(original_name="SPEAKER", friendly_name="Test", conversation_id=conversation.id)
        test_db.add(speaker)
        test_db.commit()
        test_db.refresh(speaker)

        nonexistent_segment_id = 99999

        # Reassign nonexistent segment
        reassigned = services['segment'].reassign_segment(
            conversation.id,
            nonexistent_segment_id,
            speaker.id
        )
        assert reassigned is None

        # Delete nonexistent segment
        deleted = services['segment'].delete_segment(conversation.id, nonexistent_segment_id)
        assert deleted is False

    def test_operations_on_nonexistent_tag(self, services, test_db):
        """Test tag operations on missing tag fail gracefully."""
        # Create conversation
        conversation = Conversation(title="Test", original_filename="test.mp3", file_path="/test.mp3")
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        nonexistent_tag_id = 99999

        # Get nonexistent tag
        tag = services['tag'].get_by_id(nonexistent_tag_id)
        assert tag is None

        # Update nonexistent tag
        updated = services['tag'].update_tag(nonexistent_tag_id, name="NewName")
        assert updated is None

        # Delete nonexistent tag
        deleted = services['tag'].delete_tag(nonexistent_tag_id)
        assert deleted is False

        # Remove nonexistent tag from conversation
        removed = services['tag'].remove_tag_from_conversation(conversation.id, nonexistent_tag_id)
        assert removed is None


class TestCrossConversationErrors:
    """Test that operations respect conversation boundaries."""

    @pytest.fixture
    def services(self, test_db):
        """Create required services."""
        return {
            'speaker': SpeakerService(test_db),
            'segment': SegmentService(test_db)
        }

    @pytest.fixture
    def two_conversations_with_data(self, test_db):
        """Create two separate conversations with their own data."""
        # Conversation 1
        conv1 = Conversation(title="Conv1", original_filename="c1.mp3", file_path="/c1.mp3")
        test_db.add(conv1)
        test_db.commit()
        test_db.refresh(conv1)

        speaker1 = Speaker(original_name="SPEAKER1", friendly_name="Alice", conversation_id=conv1.id)
        test_db.add(speaker1)
        test_db.commit()
        test_db.refresh(speaker1)

        segment1 = TranscriptSegment(
            conversation_id=conv1.id,
            speaker_id=speaker1.id,
            start_time="0.0",
            end_time="1.0",
            text="Conv1 text"
        )
        test_db.add(segment1)
        test_db.commit()
        test_db.refresh(segment1)

        # Conversation 2
        conv2 = Conversation(title="Conv2", original_filename="c2.mp3", file_path="/c2.mp3")
        test_db.add(conv2)
        test_db.commit()
        test_db.refresh(conv2)

        speaker2 = Speaker(original_name="SPEAKER2", friendly_name="Bob", conversation_id=conv2.id)
        test_db.add(speaker2)
        test_db.commit()
        test_db.refresh(speaker2)

        segment2 = TranscriptSegment(
            conversation_id=conv2.id,
            speaker_id=speaker2.id,
            start_time="0.0",
            end_time="1.0",
            text="Conv2 text"
        )
        test_db.add(segment2)
        test_db.commit()
        test_db.refresh(segment2)

        return {
            'conv1': conv1,
            'speaker1': speaker1,
            'segment1': segment1,
            'conv2': conv2,
            'speaker2': speaker2,
            'segment2': segment2
        }

    def test_cannot_access_speaker_from_different_conversation(
        self,
        services,
        two_conversations_with_data
    ):
        """Test that speaker operations respect conversation boundaries."""
        data = two_conversations_with_data

        # Try to rename speaker1 using conv2's ID
        renamed = services['speaker'].rename_speaker(
            data['conv2'].id,  # Wrong conversation
            data['speaker1'].original_name,
            "NewName"
        )
        assert renamed is None

        # Try to delete speaker1 using conv2's ID
        deleted = services['speaker'].delete_speaker(
            data['conv2'].id,  # Wrong conversation
            data['speaker1'].id
        )
        assert deleted is False

        # Try to merge speakers from different conversations
        merged = services['speaker'].merge_speakers(
            data['conv1'].id,
            data['speaker1'].id,
            data['speaker2'].id  # Speaker from different conversation
        )
        assert merged is False

    def test_cannot_access_segment_from_different_conversation(
        self,
        services,
        two_conversations_with_data
    ):
        """Test that segment operations respect conversation boundaries."""
        data = two_conversations_with_data

        # Try to reassign segment1 using conv2's ID
        reassigned = services['segment'].reassign_segment(
            data['conv2'].id,  # Wrong conversation
            data['segment1'].id,
            data['speaker2'].id
        )
        assert reassigned is None

        # Try to delete segment1 using conv2's ID
        deleted = services['segment'].delete_segment(
            data['conv2'].id,  # Wrong conversation
            data['segment1'].id
        )
        assert deleted is False


class TestConstraintViolations:
    """Test handling of constraint violations."""

    @pytest.fixture
    def services(self, test_db):
        """Create required services."""
        return {
            'tag': TagService(test_db),
            'conversation': ConversationService(test_db)
        }

    @pytest.fixture
    def root_tag(self, test_db):
        """Create Root tag."""
        root = Tag(name="Root", parent_id=None, is_special=True)
        test_db.add(root)
        test_db.commit()
        test_db.refresh(root)
        return root

    def test_cannot_create_duplicate_tag_name_at_same_level(
        self,
        services,
        test_db,
        root_tag
    ):
        """Test that duplicate tag names at same level are prevented."""
        # Create first tag
        tag1 = services['tag'].create_tag("Work", root_tag.id)
        assert tag1 is not None

        # Try to create duplicate
        tag2 = services['tag'].create_tag("Work", root_tag.id)
        assert tag2 is None  # Should fail due to unique constraint

    def test_cannot_create_special_tag_names(
        self,
        services,
        root_tag
    ):
        """Test that special tag names (Root, Uncategorized) cannot be created."""
        # Try to create "Root"
        root_attempt = services['tag'].create_tag("Root", root_tag.id)
        assert root_attempt is None

        # Try to create "Uncategorized"
        uncat_attempt = services['tag'].create_tag("Uncategorized", root_tag.id)
        assert uncat_attempt is None

    def test_invalid_tag_name_validation(
        self,
        services,
        root_tag
    ):
        """Test tag name validation rejects invalid characters."""
        # Tag with spaces
        tag1 = services['tag'].create_tag("Invalid Tag", root_tag.id)
        assert tag1 is None

        # Tag with special characters
        tag2 = services['tag'].create_tag("Invalid@Tag!", root_tag.id)
        assert tag2 is None

        # Valid tag names should work
        valid1 = services['tag'].create_tag("ValidTag", root_tag.id)
        assert valid1 is not None

        valid2 = services['tag'].create_tag("Valid-Tag_123", root_tag.id)
        assert valid2 is not None


class TestFileOperationErrors:
    """Test handling of file operation errors."""

    @pytest.fixture
    def services(self, test_db):
        """Create required services."""
        temp_dir = Path(tempfile.mkdtemp())
        return {
            'conversation': ConversationService(test_db),
            'file': FileService(temp_dir)
        }

    def test_regenerate_transcription_with_missing_file(
        self,
        services,
        test_db
    ):
        """Test regenerating transcription when audio file is missing."""
        # Create conversation with nonexistent file path
        conversation = services['conversation'].create_conversation(
            title="Missing File",
            original_filename="missing.mp3",
            file_path="/nonexistent/path/missing.mp3"
        )

        # Try to regenerate transcription
        regenerated = services['conversation'].regenerate_transcription(conversation.id)
        assert regenerated is None  # Should fail due to missing file

    def test_delete_conversation_handles_missing_file_gracefully(
        self,
        services,
        test_db
    ):
        """Test that deleting conversation works even if file is already gone."""
        # Create conversation with nonexistent file
        conversation = services['conversation'].create_conversation(
            title="Already Deleted File",
            original_filename="deleted.mp3",
            file_path="/nonexistent/deleted.mp3"
        )

        # Delete conversation (should succeed even though file doesn't exist)
        deleted = services['conversation'].delete_conversation(conversation.id)
        assert deleted is True

        # Verify conversation was deleted
        check = services['conversation'].get_by_id(conversation.id)
        assert check is None


class TestCascadeAndCleanup:
    """Test cascade deletion and cleanup scenarios."""

    @pytest.fixture
    def services(self, test_db):
        """Create required services."""
        return {
            'conversation': ConversationService(test_db),
            'speaker': SpeakerService(test_db)
        }

    def test_delete_conversation_cascades_properly(
        self,
        services,
        test_db
    ):
        """Test that deleting conversation cascades to all related data."""
        # Create conversation with complete data
        conversation = Conversation(
            title="Complete Conversation",
            original_filename="complete.mp3",
            file_path="/complete.mp3"
        )
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        # Create multiple speakers
        speakers = []
        for i in range(3):
            speaker = Speaker(
                original_name=f"SPEAKER_{i}",
                friendly_name=f"Speaker {i}",
                conversation_id=conversation.id
            )
            test_db.add(speaker)
            speakers.append(speaker)
        test_db.commit()
        for speaker in speakers:
            test_db.refresh(speaker)

        # Create multiple segments for each speaker
        segment_ids = []
        for speaker in speakers:
            for j in range(2):
                segment = TranscriptSegment(
                    conversation_id=conversation.id,
                    speaker_id=speaker.id,
                    start_time=f"{j}.0",
                    end_time=f"{j+1}.0",
                    text=f"Segment {j}"
                )
                test_db.add(segment)
                test_db.commit()
                test_db.refresh(segment)
                segment_ids.append(segment.id)

        speaker_ids = [s.id for s in speakers]

        # Verify everything exists
        assert len(speaker_ids) == 3
        assert len(segment_ids) == 6

        # Delete conversation
        deleted = services['conversation'].delete_conversation(conversation.id)
        assert deleted is True

        # Verify all speakers deleted
        for speaker_id in speaker_ids:
            speaker = test_db.query(Speaker).filter(Speaker.id == speaker_id).first()
            assert speaker is None

        # Verify all segments deleted
        for segment_id in segment_ids:
            segment = test_db.query(TranscriptSegment).filter(
                TranscriptSegment.id == segment_id
            ).first()
            assert segment is None

    def test_delete_speaker_cascades_to_segments(
        self,
        services,
        test_db
    ):
        """Test that deleting speaker cascades to their segments."""
        # Create conversation
        conversation = Conversation(
            title="Test",
            original_filename="test.mp3",
            file_path="/test.mp3"
        )
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        # Create speaker with segments
        speaker = Speaker(
            original_name="SPEAKER",
            friendly_name="Test",
            conversation_id=conversation.id
        )
        test_db.add(speaker)
        test_db.commit()
        test_db.refresh(speaker)

        segment_ids = []
        for i in range(5):
            segment = TranscriptSegment(
                conversation_id=conversation.id,
                speaker_id=speaker.id,
                start_time=f"{i}.0",
                end_time=f"{i+1}.0",
                text=f"Segment {i}"
            )
            test_db.add(segment)
            test_db.commit()
            test_db.refresh(segment)
            segment_ids.append(segment.id)

        # Delete speaker
        deleted = services['speaker'].delete_speaker(conversation.id, speaker.id)
        assert deleted is True

        # Verify all segments deleted
        for segment_id in segment_ids:
            segment = test_db.query(TranscriptSegment).filter(
                TranscriptSegment.id == segment_id
            ).first()
            assert segment is None
