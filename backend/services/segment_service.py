"""
Segment service for managing transcript segment operations.

Handles segment reassignment and deletion.

Phase 13 Week 4: Refactored to use Repository Pattern.
"""
from sqlalchemy.orm import Session
from typing import Optional
import logging

from backend.models import TranscriptSegment
from backend.repositories.segment_repository import SegmentRepository
from backend.repositories.speaker_repository import SpeakerRepository
from backend.events import publish_event, EventTypes

logger = logging.getLogger(__name__)


class SegmentService:
    """Business logic for transcript segment operations."""

    def __init__(
        self,
        db: Session,
        segment_repo: Optional[SegmentRepository] = None,
        speaker_repo: Optional[SpeakerRepository] = None
    ):
        """
        Initialize SegmentService with database session and optional repositories.

        Args:
            db: SQLAlchemy database session
            segment_repo: Optional SegmentRepository (created if not provided)
            speaker_repo: Optional SpeakerRepository (created if not provided)
        """
        self.db = db
        self.segment_repo = segment_repo or SegmentRepository(db)
        self.speaker_repo = speaker_repo or SpeakerRepository(db)

    def reassign_segment(
        self,
        conversation_id: int,
        segment_id: int,
        new_speaker_id: int
    ) -> Optional[TranscriptSegment]:
        """
        Reassign a segment to a different speaker.

        Args:
            conversation_id: ID of the conversation
            segment_id: ID of the segment to reassign
            new_speaker_id: ID of the target speaker

        Returns:
            Updated segment or None if not found
        """
        # Verify segment exists
        segment = self.segment_repo.get_by_id_and_conversation(
            segment_id, conversation_id
        )

        if not segment:
            return None

        # Verify target speaker exists
        speaker = self.speaker_repo.get_by_id_and_conversation(
            new_speaker_id, conversation_id
        )

        if not speaker:
            return None

        # Reassign and commit
        old_speaker_id = segment.speaker_id
        segment = self.segment_repo.reassign_speaker(segment, new_speaker_id)
        self.segment_repo.commit()
        self.segment_repo.refresh(segment)

        logger.info(f"Reassigned segment {segment_id} to speaker {new_speaker_id}")

        # Emit event
        publish_event(
            EventTypes.SEGMENT_REASSIGNED,
            segment_id=segment_id,
            conversation_id=conversation_id,
            old_speaker_id=old_speaker_id,
            new_speaker_id=new_speaker_id
        )

        return segment

    def delete_segment(
        self,
        conversation_id: int,
        segment_id: int
    ) -> bool:
        """
        Delete a transcript segment.

        Args:
            conversation_id: ID of the conversation
            segment_id: ID of the segment to delete

        Returns:
            True if deleted, False if not found
        """
        segment = self.segment_repo.get_by_id_and_conversation(
            segment_id, conversation_id
        )

        if not segment:
            return False

        self.segment_repo.delete(segment)
        self.segment_repo.commit()

        logger.info(f"Deleted segment {segment_id} from conversation {conversation_id}")

        # Emit event
        publish_event(
            EventTypes.SEGMENT_DELETED,
            segment_id=segment_id,
            conversation_id=conversation_id
        )

        return True
