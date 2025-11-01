"""
Unit tests for ConversationService.

Tests CRUD operations and core business logic.
External API integrations (WhisperX, OpenAI, yt-dlp) are tested for basic structure
but full integration testing would be in Phase 7.
"""
import pytest
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

from backend.services.conversation_service import ConversationService
from backend.models import Conversation, Speaker, TranscriptSegment, Tag


class TestConversationService:
    """Test suite for ConversationService."""

    @pytest.fixture
    def conversation_service(self, test_db):
        """Create ConversationService instance with test database."""
        return ConversationService(test_db)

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
    def conversation_with_segments(self, test_db, sample_conversation):
        """Create conversation with speakers and segments."""
        # Create speakers
        speaker1 = Speaker(
            original_name="SPEAKER_00",
            friendly_name="Alice",
            conversation_id=sample_conversation.id
        )
        speaker2 = Speaker(
            original_name="SPEAKER_01",
            friendly_name="Bob",
            conversation_id=sample_conversation.id
        )
        test_db.add(speaker1)
        test_db.add(speaker2)
        test_db.commit()
        test_db.refresh(speaker1)
        test_db.refresh(speaker2)

        # Create segments
        segment1 = TranscriptSegment(
            conversation_id=sample_conversation.id,
            speaker_id=speaker1.id,
            start_time="0.0",
            end_time="5.0",
            text="Hello, how are you?"
        )
        segment2 = TranscriptSegment(
            conversation_id=sample_conversation.id,
            speaker_id=speaker2.id,
            start_time="5.0",
            end_time="10.0",
            text="I'm doing great, thanks!"
        )
        segment3 = TranscriptSegment(
            conversation_id=sample_conversation.id,
            speaker_id=speaker1.id,
            start_time="10.0",
            end_time="15.0",
            text="That's wonderful to hear."
        )
        test_db.add(segment1)
        test_db.add(segment2)
        test_db.add(segment3)
        test_db.commit()

        test_db.refresh(sample_conversation)
        return sample_conversation

    def test_get_by_id_success(self, conversation_service, sample_conversation):
        """Test getting conversation by ID."""
        result = conversation_service.get_by_id(sample_conversation.id)

        assert result is not None
        assert result.id == sample_conversation.id
        assert result.title == "Test Conversation"

    def test_get_by_id_not_found(self, conversation_service):
        """Test getting non-existent conversation returns None."""
        result = conversation_service.get_by_id(99999)
        assert result is None

    def test_get_all_empty(self, conversation_service):
        """Test getting all conversations when none exist."""
        conversations = conversation_service.get_all()
        assert conversations == []

    def test_get_all_with_conversations(self, conversation_service, test_db):
        """Test getting all conversations."""
        # Create multiple conversations
        conv1 = Conversation(title="Conv1", original_filename="1.mp3", file_path="/1.mp3")
        conv2 = Conversation(title="Conv2", original_filename="2.mp3", file_path="/2.mp3")
        conv3 = Conversation(title="Conv3", original_filename="3.mp3", file_path="/3.mp3")
        test_db.add(conv1)
        test_db.add(conv2)
        test_db.add(conv3)
        test_db.commit()

        conversations = conversation_service.get_all()

        assert len(conversations) == 3
        titles = [c.title for c in conversations]
        assert "Conv1" in titles
        assert "Conv2" in titles
        assert "Conv3" in titles

    def test_get_all_pagination(self, conversation_service, test_db):
        """Test pagination with skip and limit."""
        # Create multiple conversations
        for i in range(10):
            conv = Conversation(
                title=f"Conv{i}",
                original_filename=f"{i}.mp3",
                file_path=f"/{i}.mp3"
            )
            test_db.add(conv)
        test_db.commit()

        # Test skip
        conversations = conversation_service.get_all(skip=5)
        assert len(conversations) == 5

        # Test limit
        conversations = conversation_service.get_all(limit=3)
        assert len(conversations) == 3

        # Test skip and limit
        conversations = conversation_service.get_all(skip=2, limit=3)
        assert len(conversations) == 3

    def test_create_conversation(self, conversation_service, test_db):
        """Test creating a new conversation."""
        result = conversation_service.create_conversation(
            title="New Conversation",
            original_filename="new.mp3",
            file_path="/path/to/new.mp3"
        )

        assert result is not None
        assert result.id is not None
        assert result.title == "New Conversation"
        assert result.original_filename == "new.mp3"
        assert result.file_path == "/path/to/new.mp3"

        # Verify in database
        db_conv = test_db.query(Conversation).filter(
            Conversation.id == result.id
        ).first()
        assert db_conv is not None
        assert db_conv.title == "New Conversation"

    def test_delete_conversation_success(self, conversation_service, test_db, sample_conversation):
        """Test deleting a conversation."""
        conversation_id = sample_conversation.id

        result = conversation_service.delete_conversation(conversation_id)

        assert result is True

        # Verify deleted
        deleted = test_db.query(Conversation).filter(
            Conversation.id == conversation_id
        ).first()
        assert deleted is None

    def test_delete_conversation_not_found(self, conversation_service):
        """Test deleting non-existent conversation returns False."""
        result = conversation_service.delete_conversation(99999)
        assert result is False

    def test_delete_conversation_with_file(self, conversation_service, test_db):
        """Test deleting conversation also deletes audio file."""
        # Create a temporary file
        temp_file = tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.mp3')
        temp_file.write("test audio content")
        temp_file.close()
        temp_path = Path(temp_file.name)

        # Create conversation with this file
        conversation = Conversation(
            title="Test",
            original_filename="test.mp3",
            file_path=str(temp_path)
        )
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        assert temp_path.exists()

        # Delete conversation
        result = conversation_service.delete_conversation(conversation.id)

        assert result is True
        assert not temp_path.exists()

    def test_delete_conversation_cascades_to_segments_and_speakers(
        self, conversation_service, test_db, conversation_with_segments
    ):
        """Test deleting conversation cascades to segments and speakers."""
        conversation_id = conversation_with_segments.id

        # Verify segments and speakers exist
        segments = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.conversation_id == conversation_id
        ).all()
        speakers = test_db.query(Speaker).filter(
            Speaker.conversation_id == conversation_id
        ).all()
        assert len(segments) == 3
        assert len(speakers) == 2

        # Delete conversation
        result = conversation_service.delete_conversation(conversation_id)
        assert result is True

        # Verify segments and speakers are deleted
        segments = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.conversation_id == conversation_id
        ).all()
        speakers = test_db.query(Speaker).filter(
            Speaker.conversation_id == conversation_id
        ).all()
        assert len(segments) == 0
        assert len(speakers) == 0

    def test_get_transcript_text(self, conversation_service, conversation_with_segments):
        """Test formatting transcript text."""
        text = conversation_service._get_transcript_text(conversation_with_segments)

        assert "Alice: Hello, how are you?" in text
        assert "Bob: I'm doing great, thanks!" in text
        assert "Alice: That's wonderful to hear." in text

    def test_get_transcript_text_empty(self, conversation_service, sample_conversation):
        """Test getting transcript text for conversation with no segments."""
        text = conversation_service._get_transcript_text(sample_conversation)
        assert text == ""

    def test_get_transcript_text_with_no_speaker(self, conversation_service, test_db, sample_conversation):
        """Test transcript text formatting when segment has no speaker."""
        # Create segment without speaker
        segment = TranscriptSegment(
            conversation_id=sample_conversation.id,
            speaker_id=None,
            start_time="0.0",
            end_time="5.0",
            text="Hello world"
        )
        test_db.add(segment)
        test_db.commit()
        test_db.refresh(sample_conversation)

        text = conversation_service._get_transcript_text(sample_conversation)

        assert "Unknown: Hello world" in text

    def test_regenerate_transcription_conversation_not_found(self, conversation_service):
        """Test regenerating transcription for non-existent conversation."""
        result = conversation_service.regenerate_transcription(99999)
        assert result is None

    def test_regenerate_transcription_file_not_found(self, conversation_service, test_db):
        """Test regenerating transcription when audio file doesn't exist."""
        conversation = Conversation(
            title="Test",
            original_filename="missing.mp3",
            file_path="/nonexistent/path.mp3"
        )
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        result = conversation_service.regenerate_transcription(conversation.id)
        assert result is None

    def test_generate_summary_no_segments(self, conversation_service, sample_conversation):
        """Test generating summary for conversation with no segments."""
        result = conversation_service.generate_summary(sample_conversation)
        assert result is None

    @patch('backend.services.conversation_service.summarization.generate_title')
    def test_generate_title_success(self, mock_generate_title, conversation_service, conversation_with_segments):
        """Test generating title with mocked OpenAI call."""
        mock_generate_title.return_value = "Generated Title"

        result = conversation_service.generate_title(conversation_with_segments)

        assert result == "Generated Title"
        assert conversation_with_segments.title == "Generated Title"
        mock_generate_title.assert_called_once()

    @patch('backend.services.conversation_service.summarization.generate_title')
    def test_generate_title_failure(self, mock_generate_title, conversation_service, conversation_with_segments):
        """Test generating title when OpenAI call fails."""
        mock_generate_title.side_effect = Exception("API Error")

        result = conversation_service.generate_title(conversation_with_segments)

        assert result is None

    @patch('backend.services.conversation_service.summarization.generate_summary')
    def test_generate_summary_success(
        self, mock_generate_summary, conversation_service, test_db, conversation_with_segments
    ):
        """Test generating summary with mocked OpenAI call."""
        mock_generate_summary.return_value = "This is a generated summary."

        result = conversation_service.generate_summary(conversation_with_segments)

        assert result == "This is a generated summary."
        test_db.refresh(conversation_with_segments)
        assert conversation_with_segments.summary == "This is a generated summary."
        mock_generate_summary.assert_called_once()

    @patch('backend.services.conversation_service.summarization.generate_summary')
    def test_generate_summary_failure(
        self, mock_generate_summary, conversation_service, conversation_with_segments
    ):
        """Test generating summary when OpenAI call fails."""
        mock_generate_summary.side_effect = Exception("API Error")

        result = conversation_service.generate_summary(conversation_with_segments)

        assert result is None

    def test_multiple_conversations_independent(self, conversation_service, test_db):
        """Test that multiple conversations are independent."""
        # Create multiple conversations
        conv1 = conversation_service.create_conversation("Conv1", "1.mp3", "/1.mp3")
        conv2 = conversation_service.create_conversation("Conv2", "2.mp3", "/2.mp3")

        assert conv1.id != conv2.id
        assert conv1.title == "Conv1"
        assert conv2.title == "Conv2"

        # Delete one shouldn't affect the other
        conversation_service.delete_conversation(conv1.id)

        remaining = conversation_service.get_by_id(conv2.id)
        assert remaining is not None
        assert remaining.id == conv2.id
