"""
Speaker repository for speaker data access.

Phase 13 Week 4: Repository Pattern Architecture

Provides data access methods specific to Speaker entities.
"""

from typing import Optional, List
from sqlalchemy.orm import Session

from backend.repositories.base import BaseRepository
from backend.models import Speaker, TranscriptSegment


class SpeakerRepository(BaseRepository[Speaker]):
    """
    Repository for Speaker entity data access.

    Extends BaseRepository with speaker-specific queries and operations.
    """

    def __init__(self, db: Session):
        """
        Initialize SpeakerRepository.

        Args:
            db: SQLAlchemy database session
        """
        super().__init__(db, Speaker)

    def get_by_conversation(self, conversation_id: int) -> List[Speaker]:
        """
        Get all speakers for a conversation.

        Args:
            conversation_id: ID of the conversation

        Returns:
            List of Speaker objects
        """
        return self.db.query(Speaker).filter(
            Speaker.conversation_id == conversation_id
        ).all()

    def get_by_original_name(
        self,
        conversation_id: int,
        original_name: str
    ) -> Optional[Speaker]:
        """
        Get speaker by original name within a conversation.

        Args:
            conversation_id: ID of the conversation
            original_name: Original speaker name from diarization

        Returns:
            Speaker object or None if not found
        """
        return self.db.query(Speaker).filter(
            Speaker.conversation_id == conversation_id,
            Speaker.original_name == original_name
        ).first()

    def get_by_id_and_conversation(
        self,
        speaker_id: int,
        conversation_id: int
    ) -> Optional[Speaker]:
        """
        Get speaker by ID ensuring it belongs to the given conversation.

        Args:
            speaker_id: ID of the speaker
            conversation_id: ID of the conversation

        Returns:
            Speaker object or None if not found
        """
        return self.db.query(Speaker).filter(
            Speaker.id == speaker_id,
            Speaker.conversation_id == conversation_id
        ).first()

    def create_speaker(
        self,
        conversation_id: int,
        original_name: str,
        friendly_name: Optional[str] = None
    ) -> Speaker:
        """
        Create a new speaker.

        Args:
            conversation_id: ID of the conversation
            original_name: Original speaker name from diarization
            friendly_name: Optional friendly name (defaults to original_name)

        Returns:
            Created Speaker object
        """
        speaker = Speaker(
            conversation_id=conversation_id,
            original_name=original_name,
            friendly_name=friendly_name or original_name
        )
        return self.create(speaker)

    def update_friendly_name(
        self,
        speaker: Speaker,
        friendly_name: str
    ) -> Speaker:
        """
        Update speaker's friendly name.

        Args:
            speaker: Speaker to update
            friendly_name: New friendly name

        Returns:
            Updated Speaker object
        """
        speaker.friendly_name = friendly_name
        return self.update(speaker)

    def reassign_segments(
        self,
        source_speaker_id: int,
        target_speaker_id: int,
        conversation_id: int
    ) -> int:
        """
        Reassign all segments from source speaker to target speaker.

        Args:
            source_speaker_id: ID of speaker to move segments from
            target_speaker_id: ID of speaker to move segments to
            conversation_id: ID of the conversation

        Returns:
            Number of segments reassigned
        """
        count = self.db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == source_speaker_id,
            TranscriptSegment.conversation_id == conversation_id
        ).update(
            {"speaker_id": target_speaker_id},
            synchronize_session=False
        )
        self.db.flush()
        return count

    def delete_all_segments(self, speaker_id: int) -> int:
        """
        Delete all segments for a speaker.

        Args:
            speaker_id: ID of the speaker

        Returns:
            Number of segments deleted
        """
        count = self.db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == speaker_id
        ).delete(synchronize_session=False)
        self.db.flush()
        return count

    def get_or_create(
        self,
        conversation_id: int,
        original_name: str,
        cache: Optional[dict] = None
    ) -> Speaker:
        """
        Get existing speaker or create new one.
        Uses optional cache to avoid duplicate queries.

        Args:
            conversation_id: ID of the conversation
            original_name: Original speaker name
            cache: Optional dictionary to cache speakers by name

        Returns:
            Speaker object (existing or newly created)
        """
        if cache is not None and original_name in cache:
            return cache[original_name]

        existing = self.get_by_original_name(conversation_id, original_name)

        if existing:
            if cache is not None:
                cache[original_name] = existing
            return existing

        new_speaker = self.create_speaker(conversation_id, original_name)

        if cache is not None:
            cache[original_name] = new_speaker

        return new_speaker
