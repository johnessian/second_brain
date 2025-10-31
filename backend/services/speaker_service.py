"""
Speaker service for managing speaker operations.

Handles speaker renaming, deletion, merging, and creation.
"""
from sqlalchemy.orm import Session
from typing import Optional
import logging
from backend.models import Speaker, TranscriptSegment

logger = logging.getLogger(__name__)


class SpeakerService:
    """Business logic for speaker management."""

    def __init__(self, db: Session):
        """
        Initialize SpeakerService with database session.

        Args:
            db: SQLAlchemy database session
        """
        self.db = db

    def rename_speaker(
        self,
        conversation_id: int,
        original_name: str,
        friendly_name: str
    ) -> Optional[Speaker]:
        """
        Rename a speaker's friendly name.

        Args:
            conversation_id: ID of the conversation
            original_name: Original speaker name from diarization
            friendly_name: New friendly name

        Returns:
            Updated Speaker object or None if not found
        """
        speaker = self.db.query(Speaker).filter(
            Speaker.conversation_id == conversation_id,
            Speaker.original_name == original_name
        ).first()

        if not speaker:
            return None

        speaker.friendly_name = friendly_name
        self.db.commit()
        self.db.refresh(speaker)

        logger.info(f"Renamed speaker '{original_name}' to '{friendly_name}' in conversation {conversation_id}")
        return speaker

    def delete_speaker(
        self,
        conversation_id: int,
        speaker_id: int
    ) -> bool:
        """
        Delete a speaker and all their segments.

        Args:
            conversation_id: ID of the conversation
            speaker_id: ID of the speaker to delete

        Returns:
            True if deleted, False if not found
        """
        speaker = self.db.query(Speaker).filter(
            Speaker.id == speaker_id,
            Speaker.conversation_id == conversation_id
        ).first()

        if not speaker:
            return False

        # Delete all segments
        self.db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == speaker_id
        ).delete()

        # Delete speaker
        self.db.delete(speaker)
        self.db.commit()

        logger.info(f"Deleted speaker {speaker_id} and their segments from conversation {conversation_id}")
        return True

    def merge_speakers(
        self,
        conversation_id: int,
        source_speaker_id: int,
        target_speaker_id: int
    ) -> bool:
        """
        Merge source speaker into target speaker.

        All segments from source speaker are reassigned to target speaker,
        then source speaker is deleted.

        Args:
            conversation_id: ID of the conversation
            source_speaker_id: Speaker to merge from (will be deleted)
            target_speaker_id: Speaker to merge into (will remain)

        Returns:
            True if successful, False if speakers not found
        """
        source = self.db.query(Speaker).filter(
            Speaker.id == source_speaker_id,
            Speaker.conversation_id == conversation_id
        ).first()

        target = self.db.query(Speaker).filter(
            Speaker.id == target_speaker_id,
            Speaker.conversation_id == conversation_id
        ).first()

        if not source or not target:
            return False

        # Reassign all segments
        updated_count = self.db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == source_speaker_id,
            TranscriptSegment.conversation_id == conversation_id
        ).update(
            {"speaker_id": target_speaker_id},
            synchronize_session=False
        )

        # Delete source speaker
        self.db.delete(source)
        self.db.commit()

        logger.info(f"Merged speaker {source_speaker_id} into {target_speaker_id} ({updated_count} segments)")
        return True

    def get_or_create_speaker(
        self,
        conversation_id: int,
        speaker_name: str,
        cache: dict
    ) -> Speaker:
        """
        Get existing speaker or create new one.
        Uses cache to avoid duplicate queries.

        Args:
            conversation_id: ID of the conversation
            speaker_name: Original speaker name
            cache: Dictionary to cache speakers by name

        Returns:
            Speaker object
        """
        if speaker_name in cache:
            return cache[speaker_name]

        existing = self.db.query(Speaker).filter(
            Speaker.conversation_id == conversation_id,
            Speaker.original_name == speaker_name
        ).first()

        if existing:
            cache[speaker_name] = existing
            return existing

        new_speaker = Speaker(
            original_name=speaker_name,
            friendly_name=speaker_name,
            conversation_id=conversation_id
        )
        self.db.add(new_speaker)
        cache[speaker_name] = new_speaker

        return new_speaker
