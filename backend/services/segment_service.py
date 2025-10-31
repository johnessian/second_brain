"""
Segment service for managing transcript segment operations.

Handles segment reassignment and deletion.
"""
from sqlalchemy.orm import Session
from typing import Optional
import logging
from backend.models import TranscriptSegment, Speaker

logger = logging.getLogger(__name__)


class SegmentService:
    """Business logic for transcript segment operations."""

    def __init__(self, db: Session):
        """
        Initialize SegmentService with database session.

        Args:
            db: SQLAlchemy database session
        """
        self.db = db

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
        segment = self.db.query(TranscriptSegment).filter(
            TranscriptSegment.id == segment_id,
            TranscriptSegment.conversation_id == conversation_id
        ).first()

        if not segment:
            return None

        # Verify target speaker exists
        speaker = self.db.query(Speaker).filter(
            Speaker.id == new_speaker_id,
            Speaker.conversation_id == conversation_id
        ).first()

        if not speaker:
            return None

        segment.speaker_id = new_speaker_id
        self.db.commit()
        self.db.refresh(segment)

        logger.info(f"Reassigned segment {segment_id} to speaker {new_speaker_id}")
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
        segment = self.db.query(TranscriptSegment).filter(
            TranscriptSegment.id == segment_id,
            TranscriptSegment.conversation_id == conversation_id
        ).first()

        if not segment:
            return False

        self.db.delete(segment)
        self.db.commit()

        logger.info(f"Deleted segment {segment_id} from conversation {conversation_id}")
        return True
