"""
Segment repository for transcript segment data access.

Phase 13 Week 4: Repository Pattern Architecture

Provides data access methods specific to TranscriptSegment entities.
"""

from typing import Optional, List
from sqlalchemy.orm import Session

from backend.repositories.base import BaseRepository
from backend.models import TranscriptSegment, Speaker


class SegmentRepository(BaseRepository[TranscriptSegment]):
    """
    Repository for TranscriptSegment entity data access.

    Extends BaseRepository with segment-specific queries and operations.
    """

    def __init__(self, db: Session):
        """
        Initialize SegmentRepository.

        Args:
            db: SQLAlchemy database session
        """
        super().__init__(db, TranscriptSegment)

    def get_by_conversation(self, conversation_id: int) -> List[TranscriptSegment]:
        """
        Get all segments for a conversation.

        Args:
            conversation_id: ID of the conversation

        Returns:
            List of TranscriptSegment objects
        """
        return self.db.query(TranscriptSegment).filter(
            TranscriptSegment.conversation_id == conversation_id
        ).all()

    def get_by_conversation_ordered(
        self,
        conversation_id: int
    ) -> List[TranscriptSegment]:
        """
        Get all segments for a conversation, ordered by start time.

        Args:
            conversation_id: ID of the conversation

        Returns:
            List of TranscriptSegment objects ordered by start_time
        """
        segments = self.get_by_conversation(conversation_id)
        return sorted(segments, key=lambda s: float(s.start_time or "0"))

    def get_by_id_and_conversation(
        self,
        segment_id: int,
        conversation_id: int
    ) -> Optional[TranscriptSegment]:
        """
        Get segment by ID ensuring it belongs to the given conversation.

        Args:
            segment_id: ID of the segment
            conversation_id: ID of the conversation

        Returns:
            TranscriptSegment object or None if not found
        """
        return self.db.query(TranscriptSegment).filter(
            TranscriptSegment.id == segment_id,
            TranscriptSegment.conversation_id == conversation_id
        ).first()

    def get_by_speaker(self, speaker_id: int) -> List[TranscriptSegment]:
        """
        Get all segments for a speaker.

        Args:
            speaker_id: ID of the speaker

        Returns:
            List of TranscriptSegment objects
        """
        return self.db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == speaker_id
        ).all()

    def create_segment(
        self,
        conversation_id: int,
        text: str,
        start_time: str,
        end_time: str,
        speaker: Optional[Speaker] = None
    ) -> TranscriptSegment:
        """
        Create a new transcript segment.

        Args:
            conversation_id: ID of the conversation
            text: Segment text content
            start_time: Start time as string
            end_time: End time as string
            speaker: Optional Speaker object

        Returns:
            Created TranscriptSegment object
        """
        segment = TranscriptSegment(
            conversation_id=conversation_id,
            text=text,
            start_time=start_time,
            end_time=end_time,
            speaker=speaker
        )
        return self.create(segment)

    def reassign_speaker(
        self,
        segment: TranscriptSegment,
        new_speaker_id: int
    ) -> TranscriptSegment:
        """
        Reassign a segment to a different speaker.

        Args:
            segment: Segment to reassign
            new_speaker_id: ID of the new speaker

        Returns:
            Updated segment
        """
        segment.speaker_id = new_speaker_id
        return self.update(segment)

    def count_by_conversation(self, conversation_id: int) -> int:
        """
        Count segments in a conversation.

        Args:
            conversation_id: ID of the conversation

        Returns:
            Number of segments
        """
        return self.db.query(TranscriptSegment).filter(
            TranscriptSegment.conversation_id == conversation_id
        ).count()

    def count_by_speaker(self, speaker_id: int) -> int:
        """
        Count segments for a speaker.

        Args:
            speaker_id: ID of the speaker

        Returns:
            Number of segments
        """
        return self.db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == speaker_id
        ).count()

    def search_text(
        self,
        query: str,
        conversation_id: Optional[int] = None,
        limit: int = 50
    ) -> List[TranscriptSegment]:
        """
        Search segments by text content.

        Args:
            query: Search query string
            conversation_id: Optional filter by conversation
            limit: Maximum results to return

        Returns:
            List of matching segments
        """
        q = self.db.query(TranscriptSegment).filter(
            TranscriptSegment.text.ilike(f"%{query}%")
        )

        if conversation_id:
            q = q.filter(TranscriptSegment.conversation_id == conversation_id)

        return q.limit(limit).all()
