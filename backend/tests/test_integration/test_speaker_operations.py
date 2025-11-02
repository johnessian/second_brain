"""
Integration tests for speaker operations across multiple services.

Tests complex speaker scenarios involving:
- Speaker merging with segment reassignment
- Speaker renaming across workflows
- Speaker deletion with cascade
- Cross-service speaker operations
"""
import pytest

from backend.services.conversation_service import ConversationService
from backend.services.speaker_service import SpeakerService
from backend.services.segment_service import SegmentService
from backend.models import Conversation, Speaker, TranscriptSegment


class TestSpeakerMergeWorkflows:
    """Test speaker merge scenarios across multiple segments and conversations."""

    @pytest.fixture
    def services(self, test_db):
        """Create all required services."""
        return {
            'conversation': ConversationService(test_db),
            'speaker': SpeakerService(test_db),
            'segment': SegmentService(test_db)
        }

    @pytest.fixture
    def conversation_with_multiple_speakers(self, test_db):
        """Create a conversation with multiple speakers and segments."""
        # Create conversation
        conversation = Conversation(
            title="Multi-Speaker Meeting",
            original_filename="meeting.mp3",
            file_path="/test/meeting.mp3"
        )
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        # Create 3 speakers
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
        speaker3 = Speaker(
            original_name="SPEAKER_02",
            friendly_name="Charlie",
            conversation_id=conversation.id
        )
        test_db.add_all([speaker1, speaker2, speaker3])
        test_db.commit()
        test_db.refresh(speaker1)
        test_db.refresh(speaker2)
        test_db.refresh(speaker3)

        # Create segments for each speaker
        segments = [
            # Alice's segments
            TranscriptSegment(conversation_id=conversation.id, speaker_id=speaker1.id,
                            start_time="0.0", end_time="3.0", text="Hello everyone."),
            TranscriptSegment(conversation_id=conversation.id, speaker_id=speaker1.id,
                            start_time="10.0", end_time="15.0", text="Let's begin the meeting."),
            # Bob's segments
            TranscriptSegment(conversation_id=conversation.id, speaker_id=speaker2.id,
                            start_time="3.0", end_time="7.0", text="Good morning."),
            TranscriptSegment(conversation_id=conversation.id, speaker_id=speaker2.id,
                            start_time="15.0", end_time="20.0", text="I agree with that."),
            # Charlie's segments
            TranscriptSegment(conversation_id=conversation.id, speaker_id=speaker3.id,
                            start_time="7.0", end_time="10.0", text="Thank you."),
        ]
        test_db.add_all(segments)
        test_db.commit()

        return conversation, [speaker1, speaker2, speaker3]

    def test_merge_two_speakers_with_multiple_segments(
        self,
        services,
        test_db,
        conversation_with_multiple_speakers
    ):
        """Test merging two speakers transfers all segments correctly."""
        conversation, speakers = conversation_with_multiple_speakers
        alice, bob, charlie = speakers

        # Verify initial state
        alice_segments = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == alice.id
        ).all()
        bob_segments = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == bob.id
        ).all()
        assert len(alice_segments) == 2
        assert len(bob_segments) == 2

        # Merge Bob into Alice (Bob was actually Alice with different microphone)
        success = services['speaker'].merge_speakers(
            conversation.id,
            bob.id,  # source
            alice.id  # target
        )
        assert success is True

        # Verify Bob is deleted
        deleted_bob = test_db.query(Speaker).filter(Speaker.id == bob.id).first()
        assert deleted_bob is None

        # Verify Alice now has all segments
        alice_segments_after = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == alice.id
        ).all()
        assert len(alice_segments_after) == 4

        # Verify Charlie still has his segment
        charlie_segments = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == charlie.id
        ).all()
        assert len(charlie_segments) == 1

        # Verify total speakers now is 2 (Alice and Charlie)
        remaining_speakers = test_db.query(Speaker).filter(
            Speaker.conversation_id == conversation.id
        ).all()
        assert len(remaining_speakers) == 2

    def test_merge_chain_multiple_speakers(
        self,
        services,
        test_db,
        conversation_with_multiple_speakers
    ):
        """Test merging multiple speakers in a chain (A←B, A←C)."""
        conversation, speakers = conversation_with_multiple_speakers
        alice, bob, charlie = speakers

        # Merge Bob into Alice
        success1 = services['speaker'].merge_speakers(
            conversation.id,
            bob.id,
            alice.id
        )
        assert success1 is True

        # Merge Charlie into Alice
        success2 = services['speaker'].merge_speakers(
            conversation.id,
            charlie.id,
            alice.id
        )
        assert success2 is True

        # Verify only Alice remains
        remaining_speakers = test_db.query(Speaker).filter(
            Speaker.conversation_id == conversation.id
        ).all()
        assert len(remaining_speakers) == 1
        assert remaining_speakers[0].id == alice.id

        # Verify Alice has all 5 segments
        alice_segments = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == alice.id
        ).all()
        assert len(alice_segments) == 5

    def test_rename_then_merge_workflow(
        self,
        services,
        test_db,
        conversation_with_multiple_speakers
    ):
        """Test renaming speakers before merging."""
        conversation, speakers = conversation_with_multiple_speakers
        alice, bob, charlie = speakers

        # Rename speakers to real names
        services['speaker'].rename_speaker(
            conversation.id,
            alice.original_name,
            "Alice Johnson"
        )
        services['speaker'].rename_speaker(
            conversation.id,
            bob.original_name,
            "Robert Smith"
        )

        # Verify renames
        test_db.refresh(alice)
        test_db.refresh(bob)
        assert alice.friendly_name == "Alice Johnson"
        assert bob.friendly_name == "Robert Smith"

        # Now merge Bob into Alice
        success = services['speaker'].merge_speakers(
            conversation.id,
            bob.id,
            alice.id
        )
        assert success is True

        # Verify Alice kept her name
        test_db.refresh(alice)
        assert alice.friendly_name == "Alice Johnson"


class TestSpeakerSegmentReassignment:
    """Test segment reassignment scenarios."""

    @pytest.fixture
    def services(self, test_db):
        """Create all required services."""
        return {
            'conversation': ConversationService(test_db),
            'speaker': SpeakerService(test_db),
            'segment': SegmentService(test_db)
        }

    @pytest.fixture
    def conversation_with_misidentified_segments(self, test_db):
        """Create conversation where diarization misidentified speakers."""
        conversation = Conversation(
            title="Misidentified Speakers",
            original_filename="confused.mp3",
            file_path="/test/confused.mp3"
        )
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        # Create 2 speakers
        alice = Speaker(
            original_name="SPEAKER_00",
            friendly_name="Alice",
            conversation_id=conversation.id
        )
        bob = Speaker(
            original_name="SPEAKER_01",
            friendly_name="Bob",
            conversation_id=conversation.id
        )
        test_db.add_all([alice, bob])
        test_db.commit()
        test_db.refresh(alice)
        test_db.refresh(bob)

        # Create segments - some wrongly assigned
        segments = [
            TranscriptSegment(conversation_id=conversation.id, speaker_id=alice.id,
                            start_time="0.0", end_time="2.0", text="I'm Alice."),
            TranscriptSegment(conversation_id=conversation.id, speaker_id=bob.id,
                            start_time="2.0", end_time="4.0", text="Actually, I'm also Alice."),  # Wrong!
            TranscriptSegment(conversation_id=conversation.id, speaker_id=alice.id,
                            start_time="4.0", end_time="6.0", text="Nice to meet you."),
            TranscriptSegment(conversation_id=conversation.id, speaker_id=bob.id,
                            start_time="6.0", end_time="8.0", text="I'm Bob for real."),
        ]
        test_db.add_all(segments)
        test_db.commit()
        for seg in segments:
            test_db.refresh(seg)

        return conversation, alice, bob, segments

    def test_reassign_misidentified_segment(
        self,
        services,
        test_db,
        conversation_with_misidentified_segments
    ):
        """Test fixing misidentified segment by reassignment."""
        conversation, alice, bob, segments = conversation_with_misidentified_segments

        # Segment at index 1 was wrongly assigned to Bob, should be Alice
        wrong_segment = segments[1]
        assert wrong_segment.speaker_id == bob.id
        assert wrong_segment.text == "Actually, I'm also Alice."

        # Reassign to correct speaker
        reassigned = services['segment'].reassign_segment(
            conversation.id,
            wrong_segment.id,
            alice.id
        )
        assert reassigned is not None
        assert reassigned.speaker_id == alice.id

        # Verify counts
        alice_segments = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == alice.id
        ).all()
        bob_segments = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == bob.id
        ).all()

        assert len(alice_segments) == 3  # Was 2, now 3
        assert len(bob_segments) == 1    # Was 2, now 1

    def test_bulk_reassignment_then_merge(
        self,
        services,
        test_db,
        conversation_with_misidentified_segments
    ):
        """Test reassigning multiple segments then merging speakers."""
        conversation, alice, bob, segments = conversation_with_misidentified_segments

        # Reassign the misidentified segment
        services['segment'].reassign_segment(
            conversation.id,
            segments[1].id,  # "Actually, I'm also Alice."
            alice.id
        )

        # Now Bob only has 1 segment
        bob_segments_before = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == bob.id
        ).all()
        assert len(bob_segments_before) == 1

        # If we decide Bob and Alice are actually the same person, merge them
        success = services['speaker'].merge_speakers(
            conversation.id,
            bob.id,
            alice.id
        )
        assert success is True

        # Verify Alice now has all 4 segments
        alice_segments_final = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == alice.id
        ).all()
        assert len(alice_segments_final) == 4


class TestSpeakerDeletionWorkflows:
    """Test speaker deletion with various scenarios."""

    @pytest.fixture
    def services(self, test_db):
        """Create all required services."""
        return {
            'conversation': ConversationService(test_db),
            'speaker': SpeakerService(test_db),
            'segment': SegmentService(test_db)
        }

    def test_delete_speaker_removes_segments(self, services, test_db):
        """Test that deleting a speaker removes all their segments."""
        # Create conversation with speaker and segments
        conversation = Conversation(
            title="Test",
            original_filename="test.mp3",
            file_path="/test.mp3"
        )
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        speaker = Speaker(
            original_name="SPEAKER_00",
            friendly_name="Test Speaker",
            conversation_id=conversation.id
        )
        test_db.add(speaker)
        test_db.commit()
        test_db.refresh(speaker)

        # Create 3 segments
        for i in range(3):
            segment = TranscriptSegment(
                conversation_id=conversation.id,
                speaker_id=speaker.id,
                start_time=f"{i}.0",
                end_time=f"{i+1}.0",
                text=f"Segment {i}"
            )
            test_db.add(segment)
        test_db.commit()

        # Verify segments exist
        segments_before = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.conversation_id == conversation.id
        ).all()
        assert len(segments_before) == 3

        # Delete speaker
        deleted = services['speaker'].delete_speaker(conversation.id, speaker.id)
        assert deleted is True

        # Verify segments also deleted
        segments_after = test_db.query(TranscriptSegment).filter(
            TranscriptSegment.conversation_id == conversation.id
        ).all()
        assert len(segments_after) == 0

    def test_delete_one_speaker_preserves_others(self, services, test_db):
        """Test deleting one speaker doesn't affect other speakers."""
        # Create conversation with 2 speakers
        conversation = Conversation(
            title="Test",
            original_filename="test.mp3",
            file_path="/test.mp3"
        )
        test_db.add(conversation)
        test_db.commit()
        test_db.refresh(conversation)

        speaker1 = Speaker(original_name="SPEAKER_00", friendly_name="Alice", conversation_id=conversation.id)
        speaker2 = Speaker(original_name="SPEAKER_01", friendly_name="Bob", conversation_id=conversation.id)
        test_db.add_all([speaker1, speaker2])
        test_db.commit()
        test_db.refresh(speaker1)
        test_db.refresh(speaker2)

        # Create segments for each
        seg1 = TranscriptSegment(conversation_id=conversation.id, speaker_id=speaker1.id,
                                start_time="0.0", end_time="1.0", text="Alice text")
        seg2 = TranscriptSegment(conversation_id=conversation.id, speaker_id=speaker2.id,
                                start_time="1.0", end_time="2.0", text="Bob text")
        test_db.add_all([seg1, seg2])
        test_db.commit()

        # Delete speaker1
        services['speaker'].delete_speaker(conversation.id, speaker1.id)

        # Verify speaker2 and their segment still exist
        speaker2_check = test_db.query(Speaker).filter(Speaker.id == speaker2.id).first()
        assert speaker2_check is not None

        seg2_check = test_db.query(TranscriptSegment).filter(TranscriptSegment.id == seg2.id).first()
        assert seg2_check is not None
        assert seg2_check.text == "Bob text"
