"""
Conversation repository for conversation data access.

Phase 13 Week 4: Repository Pattern Architecture

Provides data access methods specific to Conversation entities.
"""

from typing import Optional, List
from sqlalchemy.orm import Session

from backend.repositories.base import BaseRepository
from backend.models import Conversation, Speaker, TranscriptSegment


class ConversationRepository(BaseRepository[Conversation]):
    """
    Repository for Conversation entity data access.

    Extends BaseRepository with conversation-specific queries and operations.
    """

    def __init__(self, db: Session):
        """
        Initialize ConversationRepository.

        Args:
            db: SQLAlchemy database session
        """
        super().__init__(db, Conversation)

    def get_all_ordered(self, skip: int = 0, limit: int = 100) -> List[Conversation]:
        """
        Get all conversations ordered by creation date (newest first).

        Args:
            skip: Number of records to skip
            limit: Maximum number of records to return

        Returns:
            List of Conversation objects ordered by created_at desc
        """
        return self.db.query(Conversation).order_by(
            Conversation.created_at.desc()
        ).offset(skip).limit(limit).all()

    def create_from_fields(
        self,
        title: str,
        original_filename: str,
        file_path: str
    ) -> Conversation:
        """
        Create a new conversation with the given fields.

        Args:
            title: Conversation title
            original_filename: Original filename of uploaded audio
            file_path: Path to saved audio file

        Returns:
            Created Conversation object
        """
        conversation = Conversation(
            title=title,
            original_filename=original_filename,
            file_path=file_path
        )
        return self.create(conversation)

    def update_title(self, conversation: Conversation, title: str) -> Conversation:
        """
        Update conversation title.

        Args:
            conversation: Conversation to update
            title: New title

        Returns:
            Updated conversation
        """
        conversation.title = title
        return self.update(conversation)

    def update_summary(self, conversation: Conversation, summary: str) -> Conversation:
        """
        Update conversation summary.

        Args:
            conversation: Conversation to update
            summary: New summary

        Returns:
            Updated conversation
        """
        conversation.summary = summary
        return self.update(conversation)

    def delete_all_segments(self, conversation_id: int) -> int:
        """
        Delete all segments for a conversation.

        Args:
            conversation_id: ID of the conversation

        Returns:
            Number of segments deleted
        """
        count = self.db.query(TranscriptSegment).filter(
            TranscriptSegment.conversation_id == conversation_id
        ).delete(synchronize_session=False)
        self.db.flush()
        return count

    def delete_all_speakers(self, conversation_id: int) -> int:
        """
        Delete all speakers for a conversation.

        Args:
            conversation_id: ID of the conversation

        Returns:
            Number of speakers deleted
        """
        count = self.db.query(Speaker).filter(
            Speaker.conversation_id == conversation_id
        ).delete(synchronize_session=False)
        self.db.flush()
        return count

    def get_with_segments(self, conversation_id: int) -> Optional[Conversation]:
        """
        Get conversation with eagerly loaded segments.

        Args:
            conversation_id: ID of the conversation

        Returns:
            Conversation with segments loaded, or None if not found
        """
        return self.db.query(Conversation).filter(
            Conversation.id == conversation_id
        ).first()

    def search_by_title(self, query: str, limit: int = 10) -> List[Conversation]:
        """
        Search conversations by title.

        Args:
            query: Search query string
            limit: Maximum results to return

        Returns:
            List of matching conversations
        """
        return self.db.query(Conversation).filter(
            Conversation.title.ilike(f"%{query}%")
        ).limit(limit).all()
