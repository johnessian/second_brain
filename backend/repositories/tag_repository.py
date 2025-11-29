"""
Tag repository for tag data access.

Phase 13 Week 4: Repository Pattern Architecture

Provides data access methods specific to Tag entities.
"""

from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from backend.repositories.base import BaseRepository
from backend.models import Tag, Conversation


class TagRepository(BaseRepository[Tag]):
    """
    Repository for Tag entity data access.

    Extends BaseRepository with tag-specific queries and operations.
    """

    def __init__(self, db: Session):
        """
        Initialize TagRepository.

        Args:
            db: SQLAlchemy database session
        """
        super().__init__(db, Tag)

    def get_root_tag(self) -> Optional[Tag]:
        """
        Get the Root tag.

        Returns:
            Root Tag object or None if not found
        """
        return self.db.query(Tag).filter(
            Tag.name == "Root",
            Tag.parent_id == None
        ).first()

    def get_uncategorized_tag(self) -> Optional[Tag]:
        """
        Get the Uncategorized tag.

        Returns:
            Uncategorized Tag object or None if not found
        """
        return self.db.query(Tag).filter(
            Tag.name == "Uncategorized"
        ).first()

    def get_by_name(self, name: str) -> Optional[Tag]:
        """
        Get tag by name.

        Args:
            name: Tag name

        Returns:
            Tag object or None if not found
        """
        return self.db.query(Tag).filter(Tag.name == name).first()

    def get_by_name_and_parent(
        self,
        name: str,
        parent_id: Optional[int]
    ) -> Optional[Tag]:
        """
        Get tag by name within a specific parent.

        Args:
            name: Tag name
            parent_id: Parent tag ID (None for root level)

        Returns:
            Tag object or None if not found
        """
        return self.db.query(Tag).filter(
            Tag.name == name,
            Tag.parent_id == parent_id
        ).first()

    def get_children(self, parent_id: int) -> List[Tag]:
        """
        Get all child tags of a parent.

        Args:
            parent_id: Parent tag ID

        Returns:
            List of child Tag objects
        """
        return self.db.query(Tag).filter(
            Tag.parent_id == parent_id
        ).all()

    def create_tag(
        self,
        name: str,
        parent_id: Optional[int] = None,
        is_special: bool = False
    ) -> Optional[Tag]:
        """
        Create a new tag.

        Args:
            name: Tag name
            parent_id: Optional parent tag ID
            is_special: Whether this is a special system tag

        Returns:
            Created Tag object or None if duplicate
        """
        tag = Tag(
            name=name,
            parent_id=parent_id,
            is_special=is_special
        )

        try:
            self.db.add(tag)
            self.db.flush()
            return tag
        except IntegrityError:
            self.db.rollback()
            return None

    def update_name(self, tag: Tag, name: str) -> Optional[Tag]:
        """
        Update tag name.

        Args:
            tag: Tag to update
            name: New name

        Returns:
            Updated Tag or None if duplicate name
        """
        tag.name = name

        try:
            self.db.flush()
            return tag
        except IntegrityError:
            self.db.rollback()
            return None

    def update_parent(self, tag: Tag, parent_id: Optional[int]) -> Tag:
        """
        Update tag parent.

        Args:
            tag: Tag to update
            parent_id: New parent ID

        Returns:
            Updated Tag
        """
        tag.parent_id = parent_id
        self.db.flush()
        return tag

    def has_children(self, tag_id: int) -> bool:
        """
        Check if tag has children.

        Args:
            tag_id: Tag ID to check

        Returns:
            True if tag has children
        """
        return self.db.query(Tag).filter(
            Tag.parent_id == tag_id
        ).first() is not None

    def has_conversations(self, tag: Tag) -> bool:
        """
        Check if tag is assigned to any conversations.

        Args:
            tag: Tag to check

        Returns:
            True if tag has conversations
        """
        return len(tag.conversations) > 0

    def get_conversation(self, conversation_id: int) -> Optional[Conversation]:
        """
        Get a conversation by ID.

        Args:
            conversation_id: Conversation ID

        Returns:
            Conversation object or None
        """
        return self.db.get(Conversation, conversation_id)

    def assign_tags_to_conversation(
        self,
        conversation: Conversation,
        tags: List[Tag]
    ) -> None:
        """
        Assign tags to a conversation.

        Args:
            conversation: Conversation to tag
            tags: List of tags to assign
        """
        conversation.tags = tags
        self.db.flush()

    def remove_tag_from_conversation(
        self,
        conversation: Conversation,
        tag: Tag
    ) -> None:
        """
        Remove a tag from a conversation.

        Args:
            conversation: Conversation to untag
            tag: Tag to remove
        """
        if tag in conversation.tags:
            conversation.tags.remove(tag)
            self.db.flush()

    def add_tag_to_conversation(
        self,
        conversation: Conversation,
        tag: Tag
    ) -> None:
        """
        Add a tag to a conversation.

        Args:
            conversation: Conversation to tag
            tag: Tag to add
        """
        if tag not in conversation.tags:
            conversation.tags.append(tag)
            self.db.flush()
