"""
Integration tests for export operations.

Tests conversation export functionality including Google Drive export.
"""
import pytest
from backend.models import Conversation, Speaker, TranscriptSegment
from backend import schemas


class TestGoogleDriveExport:
    """Test Google Drive export endpoint"""

    def test_save_to_gdrive_endpoint_exists(self, test_db, client):
        """
        Smoke test: Verify save-to-gdrive endpoint exists and responds.

        This test ensures the endpoint was not accidentally removed during refactoring.
        It doesn't require Google Drive configuration to run.
        """
        # Create a conversation with segments
        conversation = Conversation(
            title="Test Conversation",
            original_filename="test.mp3",
            file_path="/tmp/test.mp3"
        )
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        # Add speaker
        speaker = Speaker(
            original_name="SPEAKER_00",
            friendly_name="Alice",
            conversation_id=conversation.id
        )
        test_db.add(speaker)
        test_db.commit()
        test_db.refresh(speaker)

        # Add segments
        segment1 = TranscriptSegment(
            text="Hello world",
            start_time="0.0",
            end_time="1.5",
            conversation_id=conversation.id,
            speaker_id=speaker.id
        )
        test_db.add(segment1)
        test_db.commit()

        # Call the endpoint
        response = client.post(
            f"/conversations/{conversation.id}/save-to-gdrive",
            json={"date": "2025-11-04", "time": "12:00"}
        )

        # Should NOT return 404 (endpoint exists)
        # May return 500 if Google Drive not configured - that's OK for this test
        assert response.status_code != 404, \
            "save-to-gdrive endpoint is missing (404). Was it accidentally removed during refactoring?"

        # If we get here, endpoint exists (success!)

    def test_save_to_gdrive_validates_conversation_exists(self, test_db, client):
        """Test that endpoint returns 404 for nonexistent conversation"""
        response = client.post(
            "/conversations/99999/save-to-gdrive",
            json={"date": "2025-11-04", "time": "12:00"}
        )

        assert response.status_code == 404

    def test_save_to_gdrive_validates_conversation_has_segments(self, test_db, client):
        """Test that endpoint returns 400 for conversation with no segments"""
        # Create conversation without segments
        conversation = Conversation(
            title="Empty Conversation",
            original_filename="empty.mp3",
            file_path="/tmp/empty.mp3"
        )
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        response = client.post(
            f"/conversations/{conversation.id}/save-to-gdrive",
            json={"date": "2025-11-04", "time": "12:00"}
        )

        assert response.status_code == 400

    def test_save_to_gdrive_request_validation(self, test_db, client):
        """Test that endpoint validates required request fields"""
        conversation = Conversation(
            title="Test",
            original_filename="test.mp3",
            file_path="/tmp/test.mp3"
        )
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        # Missing date field
        response = client.post(
            f"/conversations/{conversation.id}/save-to-gdrive",
            json={"time": "12:00"}
        )
        assert response.status_code == 422  # Validation error

        # Missing time field
        response = client.post(
            f"/conversations/{conversation.id}/save-to-gdrive",
            json={"date": "2025-11-04"}
        )
        assert response.status_code == 422  # Validation error


class TestSRTGeneration:
    """Test SRT transcript generation (used by Google Drive export)"""

    def test_srt_generation_with_multiple_speakers(self, test_db):
        """Test that SRT generation handles multiple speakers correctly"""
        from backend.services.conversation_service import ConversationService

        # Create conversation
        conversation = Conversation(
            title="Multi-Speaker Test",
            original_filename="test.mp3",
            file_path="/tmp/test.mp3"
        )
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        # Create speakers
        speaker1 = Speaker(
            original_name="SPEAKER_00",
            friendly_name="Alice",
            conversation_id=conversation.id
        )
        speaker2 = Speaker(
            original_name="SPEAKER_01",
            friendly_name="Bob",
            conversation_id=conversation.id
        )
        test_db.add_all([speaker1, speaker2])
        test_db.commit()
        test_db.refresh(speaker1)
        test_db.refresh(speaker2)

        # Create segments
        segments = [
            TranscriptSegment(
                text="Hello, how are you?",
                start_time="0.0",
                end_time="2.0",
                conversation_id=conversation.id,
                speaker_id=speaker1.id
            ),
            TranscriptSegment(
                text="I'm good, thanks!",
                start_time="2.5",
                end_time="4.0",
                conversation_id=conversation.id,
                speaker_id=speaker2.id
            ),
            TranscriptSegment(
                text="Great to hear!",
                start_time="4.5",
                end_time="6.0",
                conversation_id=conversation.id,
                speaker_id=speaker1.id
            ),
        ]
        test_db.add_all(segments)
        test_db.commit()

        # Generate SRT
        service = ConversationService(test_db)
        srt_content, filename = service.generate_srt_transcript(
            conversation.id,
            "2025-11-04",
            "14:30"
        )

        # Verify SRT format
        assert "1\n" in srt_content  # Entry number
        assert "00:00:00,000 --> 00:00:02,000" in srt_content  # Timestamp
        assert "Alice: Hello, how are you?" in srt_content  # Speaker and text
        assert "Bob: I'm good, thanks!" in srt_content
        assert "Alice: Great to hear!" in srt_content

        # Verify filename format
        assert filename.startswith("2025-11-04_14:30_")
        assert filename.endswith(".srt.txt")

    def test_srt_generation_sorts_by_time(self, test_db):
        """Test that SRT generation sorts segments by start time"""
        from backend.services.conversation_service import ConversationService

        conversation = Conversation(
            title="Time Order Test",
            original_filename="test.mp3",
            file_path="/tmp/test.mp3"
        )
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        speaker = Speaker(
            original_name="SPEAKER_00",
            friendly_name="Speaker",
            conversation_id=conversation.id
        )
        test_db.add(speaker)
        test_db.commit()
        test_db.refresh(speaker)

        # Add segments OUT OF ORDER
        segments = [
            TranscriptSegment(
                text="Third",
                start_time="5.0",
                end_time="6.0",
                conversation_id=conversation.id,
                speaker_id=speaker.id
            ),
            TranscriptSegment(
                text="First",
                start_time="0.0",
                end_time="1.0",
                conversation_id=conversation.id,
                speaker_id=speaker.id
            ),
            TranscriptSegment(
                text="Second",
                start_time="2.0",
                end_time="3.0",
                conversation_id=conversation.id,
                speaker_id=speaker.id
            ),
        ]
        test_db.add_all(segments)
        test_db.commit()

        # Generate SRT
        service = ConversationService(test_db)
        srt_content, _ = service.generate_srt_transcript(
            conversation.id,
            "2025-11-04",
            "12:00"
        )

        # Verify segments are in time order
        first_pos = srt_content.index("First")
        second_pos = srt_content.index("Second")
        third_pos = srt_content.index("Third")

        assert first_pos < second_pos < third_pos

    def test_srt_generation_handles_special_characters_in_title(self, test_db):
        """Test that SRT filename sanitizes special characters"""
        from backend.services.conversation_service import ConversationService

        conversation = Conversation(
            title="Test/With\\Special:Characters?",
            original_filename="test.mp3",
            file_path="/tmp/test.mp3"
        )
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        speaker = Speaker(
            original_name="SPEAKER_00",
            conversation_id=conversation.id
        )
        test_db.add(speaker)
        test_db.commit()
        test_db.refresh(speaker)

        segment = TranscriptSegment(
            text="Test",
            start_time="0.0",
            end_time="1.0",
            conversation_id=conversation.id,
            speaker_id=speaker.id
        )
        test_db.add(segment)
        test_db.commit()

        # Generate SRT
        service = ConversationService(test_db)
        _, filename = service.generate_srt_transcript(
            conversation.id,
            "2025-11-04",
            "12:00"
        )

        # Verify special characters are sanitized
        # Slashes and backslashes should be removed
        assert "/" not in filename
        assert "\\" not in filename
        # Question marks should be removed
        assert "?" not in filename
        # Note: Colons are allowed in the sanitization logic (see conversation_service.py)
        # They're kept along with "_.:-" characters
