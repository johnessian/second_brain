"""
Speaker service for managing speaker operations.

Handles speaker renaming, deletion, merging, and creation.

Phase 13 Week 4: Refactored to use Repository Pattern.
"""
from sqlalchemy.orm import Session
from typing import Optional
import logging

from backend.models import Speaker
from backend.repositories.speaker_repository import SpeakerRepository
from backend.events import publish_event, EventTypes

logger = logging.getLogger(__name__)


class SpeakerService:
    """Business logic for speaker management."""

    def __init__(
        self,
        db: Session,
        speaker_repo: Optional[SpeakerRepository] = None
    ):
        """
        Initialize SpeakerService with database session and optional repository.

        Args:
            db: SQLAlchemy database session
            speaker_repo: Optional SpeakerRepository (created if not provided)
        """
        self.db = db
        self.speaker_repo = speaker_repo or SpeakerRepository(db)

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
        speaker = self.speaker_repo.get_by_original_name(
            conversation_id, original_name
        )

        if not speaker:
            return None

        speaker = self.speaker_repo.update_friendly_name(speaker, friendly_name)
        self.speaker_repo.commit()
        self.speaker_repo.refresh(speaker)

        logger.info(f"Renamed speaker '{original_name}' to '{friendly_name}' in conversation {conversation_id}")

        # Emit event
        publish_event(
            EventTypes.SPEAKER_RENAMED,
            speaker_id=speaker.id,
            conversation_id=conversation_id,
            original_name=original_name,
            new_friendly_name=friendly_name
        )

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
        speaker = self.speaker_repo.get_by_id_and_conversation(
            speaker_id, conversation_id
        )

        if not speaker:
            return False

        # Delete all segments first
        self.speaker_repo.delete_all_segments(speaker_id)

        # Delete speaker
        self.speaker_repo.delete(speaker)
        self.speaker_repo.commit()

        logger.info(f"Deleted speaker {speaker_id} and their segments from conversation {conversation_id}")

        # Emit event
        publish_event(
            EventTypes.SPEAKER_DELETED,
            speaker_id=speaker_id,
            conversation_id=conversation_id
        )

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
        source = self.speaker_repo.get_by_id_and_conversation(
            source_speaker_id, conversation_id
        )

        target = self.speaker_repo.get_by_id_and_conversation(
            target_speaker_id, conversation_id
        )

        if not source or not target:
            return False

        # Reassign all segments
        updated_count = self.speaker_repo.reassign_segments(
            source_speaker_id, target_speaker_id, conversation_id
        )

        # Delete source speaker
        self.speaker_repo.delete(source)
        self.speaker_repo.commit()

        logger.info(f"Merged speaker {source_speaker_id} into {target_speaker_id} ({updated_count} segments)")

        # Emit event
        publish_event(
            EventTypes.SPEAKER_MERGED,
            source_speaker_id=source_speaker_id,
            target_speaker_id=target_speaker_id,
            conversation_id=conversation_id,
            segments_moved=updated_count
        )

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
        return self.speaker_repo.get_or_create(
            conversation_id, speaker_name, cache
        )
