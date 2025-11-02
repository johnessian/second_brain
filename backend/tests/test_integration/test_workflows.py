"""
Integration tests for complete user workflows.

Tests end-to-end scenarios involving multiple services working together:
- Upload → Transcribe → Title generation
- Upload → Transcribe → Summary generation
- Full conversation lifecycle
"""
import pytest
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock
from io import BytesIO

from backend.services.conversation_service import ConversationService
from backend.services.file_service import FileService
from backend.services.tag_service import TagService
from backend.models import Conversation, Speaker, TranscriptSegment, Tag


class TestUploadTranscribeTitleWorkflow:
    """Test the complete workflow of uploading, transcribing, and generating title."""

    @pytest.fixture
    def temp_upload_dir(self):
        """Create a temporary directory for uploads."""
        temp_dir = Path(tempfile.mkdtemp())
        yield temp_dir
        # Cleanup
        import shutil
        if temp_dir.exists():
            shutil.rmtree(temp_dir)

    @pytest.fixture
    def file_service(self, temp_upload_dir):
        """Create FileService with temp directory."""
        return FileService(temp_upload_dir)

    @pytest.fixture
    def conversation_service(self, test_db):
        """Create ConversationService."""
        return ConversationService(test_db)

    @pytest.fixture
    def mock_transcription_result(self):
        """Mock WhisperX transcription result."""
        return {
            "segments": [
                {
                    "text": "Hello, welcome to the meeting.",
                    "start": 0.0,
                    "end": 3.5,
                    "speaker": "SPEAKER_00"
                },
                {
                    "text": "Thank you for having me.",
                    "start": 3.5,
                    "end": 5.2,
                    "speaker": "SPEAKER_01"
                },
                {
                    "text": "Let's discuss the project timeline.",
                    "start": 5.2,
                    "end": 8.0,
                    "speaker": "SPEAKER_00"
                }
            ]
        }

    @patch('backend.services.conversation_service.transcription.transcribe_audio')
    @patch('backend.services.conversation_service.transcription._whisper_model', new=MagicMock())
    @patch('backend.services.conversation_service.summarization.generate_title')
    def test_complete_upload_transcribe_title_workflow(
        self,
        mock_generate_title,
        mock_transcribe,
        file_service,
        conversation_service,
        test_db,
        temp_upload_dir,
        mock_transcription_result
    ):
        """Test complete workflow: upload file → transcribe → generate title."""
        # Setup mocks
        mock_transcribe.return_value = mock_transcription_result
        mock_generate_title.return_value = "Project Timeline Discussion"

        # Step 1: Upload file
        file_content = BytesIO(b"fake audio content")
        file_path = file_service.save_upload("test_audio.mp3", file_content)
        assert file_path.exists()

        # Step 2: Create conversation
        conversation = conversation_service.create_conversation(
            title="Untitled Conversation",
            original_filename="test_audio.mp3",
            file_path=str(file_path)
        )
        assert conversation.id is not None
        assert conversation.title == "Untitled Conversation"

        # Step 3: Process transcription
        success = conversation_service.process_transcription(conversation, language="en")
        assert success is True

        # Verify transcription was called
        mock_transcribe.assert_called_once()

        # Step 4: Verify speakers and segments created
        test_db.refresh(conversation)
        speakers = test_db.query(Speaker).filter(
            Speaker.conversation_id == conversation.id
        ).all()
        assert len(speakers) == 2
        assert speakers[0].original_name == "SPEAKER_00"
        assert speakers[1].original_name == "SPEAKER_01"

        segments = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.conversation_id == conversation.id
        ).all()
        assert len(segments) == 3
        assert segments[0].text == "Hello, welcome to the meeting."
        assert segments[1].text == "Thank you for having me."
        assert segments[2].text == "Let's discuss the project timeline."

        # Step 5: Generate title
        title = conversation_service.generate_title(conversation)
        assert title == "Project Timeline Discussion"
        mock_generate_title.assert_called_once()

        # Step 6: Verify final state
        test_db.refresh(conversation)
        assert conversation.title == "Project Timeline Discussion"
        assert len(conversation.transcript_segments) == 3
        assert len(conversation.speakers) == 2

    @patch('backend.services.conversation_service.transcription.transcribe_audio')
    @patch('backend.services.conversation_service.transcription._whisper_model', new=MagicMock())
    @patch('backend.services.conversation_service.summarization.generate_summary')
    def test_complete_upload_transcribe_summary_workflow(
        self,
        mock_generate_summary,
        mock_transcribe,
        file_service,
        conversation_service,
        test_db,
        temp_upload_dir,
        mock_transcription_result
    ):
        """Test complete workflow: upload → transcribe → generate summary."""
        # Setup mocks
        mock_transcribe.return_value = mock_transcription_result
        mock_generate_summary.return_value = "Discussion about project timeline and deliverables."

        # Upload and create conversation
        file_content = BytesIO(b"fake audio content")
        file_path = file_service.save_upload("meeting.mp3", file_content)
        conversation = conversation_service.create_conversation(
            title="Team Meeting",
            original_filename="meeting.mp3",
            file_path=str(file_path)
        )

        # Process transcription
        success = conversation_service.process_transcription(conversation)
        assert success is True

        # Generate summary
        summary = conversation_service.generate_summary(conversation)
        assert summary == "Discussion about project timeline and deliverables."

        # Verify final state
        test_db.refresh(conversation)
        assert conversation.summary is not None
        assert conversation.summary == "Discussion about project timeline and deliverables."

    @patch('backend.services.conversation_service.transcription.transcribe_audio')
    @patch('backend.services.conversation_service.transcription._whisper_model', new=MagicMock())
    def test_transcription_failure_handling(
        self,
        mock_transcribe,
        file_service,
        conversation_service,
        temp_upload_dir
    ):
        """Test handling of transcription failure."""
        # Setup mock to return empty segments
        mock_transcribe.return_value = {"segments": []}

        # Upload and create conversation
        file_content = BytesIO(b"fake audio content")
        file_path = file_service.save_upload("bad_audio.mp3", file_content)
        conversation = conversation_service.create_conversation(
            title="Bad Audio",
            original_filename="bad_audio.mp3",
            file_path=str(file_path)
        )

        # Process transcription should fail
        success = conversation_service.process_transcription(conversation)
        assert success is False

    @patch('backend.services.conversation_service.transcription.transcribe_audio')
    @patch('backend.services.conversation_service.transcription._whisper_model', new=MagicMock())
    @patch('backend.services.conversation_service.summarization.generate_title')
    def test_regenerate_transcription_workflow(
        self,
        mock_generate_title,
        mock_transcribe,
        conversation_service,
        test_db,
        temp_upload_dir,
        mock_transcription_result
    ):
        """Test regenerating transcription for existing conversation."""
        # Setup mocks
        mock_transcribe.return_value = mock_transcription_result
        mock_generate_title.return_value = "Updated Title"

        # Create a temporary audio file
        audio_file = temp_upload_dir / "test.mp3"
        audio_file.write_bytes(b"fake audio content")

        # Create conversation with initial transcription
        conversation = conversation_service.create_conversation(
            title="Initial Title",
            original_filename="test.mp3",
            file_path=str(audio_file)
        )
        conversation_service.process_transcription(conversation)
        conversation_service.generate_title(conversation)

        # Verify initial state
        test_db.refresh(conversation)
        initial_segment_count = len(conversation.transcript_segments)
        initial_speaker_count = len(conversation.speakers)
        assert initial_segment_count == 3
        assert initial_speaker_count == 2

        # Regenerate with different language
        new_transcription_result = {
            "segments": [
                {
                    "text": "New transcription text.",
                    "start": 0.0,
                    "end": 2.0,
                    "speaker": "SPEAKER_00"
                }
            ]
        }
        mock_transcribe.return_value = new_transcription_result
        mock_generate_title.return_value = "Regenerated Title"

        regenerated = conversation_service.regenerate_transcription(
            conversation.id,
            language="ro"
        )

        assert regenerated is not None
        test_db.refresh(regenerated)

        # Verify old segments/speakers deleted and new ones created
        assert len(regenerated.transcript_segments) == 1
        assert len(regenerated.speakers) == 1
        assert regenerated.transcript_segments[0].text == "New transcription text."
        assert regenerated.title == "Regenerated Title"


class TestConversationLifecycleWorkflow:
    """Test complete conversation lifecycle from creation to deletion."""

    @pytest.fixture
    def conversation_service(self, test_db):
        """Create ConversationService."""
        return ConversationService(test_db)

    @pytest.fixture
    def tag_service(self, test_db):
        """Create TagService."""
        return TagService(test_db)

    @pytest.fixture
    def root_and_uncategorized_tags(self, test_db):
        """Create Root and Uncategorized tags."""
        root = Tag(name="Root", parent_id=None, is_special=True)
        test_db.add(root)
        test_db.commit()
        test_db.refresh(root)

        uncategorized = Tag(name="Uncategorized", parent_id=root.id, is_special=True)
        test_db.add(uncategorized)
        test_db.commit()
        test_db.refresh(uncategorized)

        return root, uncategorized

    def test_complete_conversation_lifecycle(
        self,
        conversation_service,
        tag_service,
        test_db,
        root_and_uncategorized_tags
    ):
        """Test complete lifecycle: create → tag → retrieve → delete."""
        root, uncategorized = root_and_uncategorized_tags

        # Step 1: Create conversation
        conversation = conversation_service.create_conversation(
            title="Lifecycle Test",
            original_filename="test.mp3",
            file_path="/test/path.mp3"
        )
        assert conversation.id is not None

        # Step 2: Assign tags
        tags = tag_service.assign_tags_to_conversation(
            conversation.id,
            ["Work", "Meeting"]
        )
        assert tags is not None
        assert len(tags) == 2

        # Step 3: Retrieve conversation
        retrieved = conversation_service.get_by_id(conversation.id)
        assert retrieved is not None
        assert retrieved.title == "Lifecycle Test"
        assert len(retrieved.tags) == 2

        # Step 4: Verify in list
        all_conversations = conversation_service.get_all()
        assert any(c.id == conversation.id for c in all_conversations)

        # Step 5: Delete conversation
        deleted = conversation_service.delete_conversation(conversation.id)
        assert deleted is True

        # Step 6: Verify deletion
        not_found = conversation_service.get_by_id(conversation.id)
        assert not_found is None

    def test_pagination_workflow(self, conversation_service, test_db):
        """Test pagination with multiple conversations."""
        # Create 15 conversations
        for i in range(15):
            conversation_service.create_conversation(
                title=f"Conversation {i}",
                original_filename=f"test{i}.mp3",
                file_path=f"/test{i}.mp3"
            )

        # Test pagination
        page1 = conversation_service.get_all(skip=0, limit=5)
        assert len(page1) == 5

        page2 = conversation_service.get_all(skip=5, limit=5)
        assert len(page2) == 5

        page3 = conversation_service.get_all(skip=10, limit=5)
        assert len(page3) == 5

        # Verify no overlap
        page1_ids = {c.id for c in page1}
        page2_ids = {c.id for c in page2}
        page3_ids = {c.id for c in page3}

        assert len(page1_ids & page2_ids) == 0
        assert len(page2_ids & page3_ids) == 0
        assert len(page1_ids & page3_ids) == 0
