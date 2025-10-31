"""
Tag service for managing hierarchical tags.

Handles tag CRUD operations, tag assignments to conversations,
and tag hierarchy management.
"""
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import Optional, List
import logging
import re

from backend.models import Tag, Conversation

logger = logging.getLogger(__name__)


class TagService:
    """Business logic for tag management."""

    def __init__(self, db: Session):
        """
        Initialize TagService with database session.

        Args:
            db: SQLAlchemy database session
        """
        self.db = db

    def get_all(self) -> List[Tag]:
        """
        Get all tags.

        Returns:
            List of all Tag objects
        """
        return self.db.query(Tag).all()

    def get_by_id(self, tag_id: int) -> Optional[Tag]:
        """
        Get tag by ID.

        Args:
            tag_id: Tag ID

        Returns:
            Tag object or None if not found
        """
        return self.db.query(Tag).get(tag_id)

    def create_tag(
        self,
        name: str,
        parent_id: Optional[int] = None
    ) -> Optional[Tag]:
        """
        Create a new tag.

        Args:
            name: Tag name (alphanumeric, dashes, underscores)
            parent_id: Optional parent tag ID

        Returns:
            Created tag or None if validation fails
        """
        # Validate name
        if not re.match(r'^[A-Za-z0-9_-]+$', name):
            logger.warning(f"Invalid tag name: {name}")
            return None

        # Prevent creating special tags
        if name in ["Root", "Uncategorized"]:
            logger.warning(f"Cannot create special tag: {name}")
            return None

        # Default to Root if no parent specified
        if parent_id is None:
            root = self.db.query(Tag).filter(
                Tag.name == "Root",
                Tag.parent_id == None
            ).first()
            if root:
                parent_id = root.id

        tag = Tag(name=name, parent_id=parent_id)
        self.db.add(tag)

        try:
            self.db.commit()
            self.db.refresh(tag)
            logger.info(f"Created tag: {name} (ID: {tag.id})")
            return tag
        except IntegrityError:
            self.db.rollback()
            logger.warning(f"Tag already exists: {name}")
            return None

    def update_tag(
        self,
        tag_id: int,
        name: Optional[str] = None,
        parent_id: Optional[int] = None
    ) -> Optional[Tag]:
        """
        Update tag name or parent.

        Args:
            tag_id: Tag ID
            name: New tag name (optional)
            parent_id: New parent tag ID (optional)

        Returns:
            Updated Tag object or None if failed
        """
        tag = self.get_by_id(tag_id)

        if not tag:
            return None

        if tag.is_special:
            logger.warning(f"Cannot modify special tag: {tag.name}")
            return None

        if name:
            if not re.match(r'^[A-Za-z0-9_-]+$', name):
                logger.warning(f"Invalid tag name: {name}")
                return None
            tag.name = name

        if parent_id is not None:
            tag.parent_id = parent_id

        try:
            self.db.commit()
            self.db.refresh(tag)
            logger.info(f"Updated tag {tag_id}")
            return tag
        except IntegrityError:
            self.db.rollback()
            logger.warning(f"Tag name already exists at this level")
            return None

    def delete_tag(self, tag_id: int) -> bool:
        """
        Delete tag if it has no children or conversations.

        Args:
            tag_id: Tag ID

        Returns:
            True if deleted, False if cannot delete
        """
        tag = self.get_by_id(tag_id)

        if not tag:
            return False

        if tag.is_special:
            logger.warning(f"Cannot delete special tag: {tag.name}")
            return False

        if tag.children:
            logger.warning(f"Cannot delete tag with children: {tag.name}")
            return False

        if tag.conversations:
            logger.warning(f"Cannot delete tag with conversations: {tag.name}")
            return False

        self.db.delete(tag)
        self.db.commit()

        logger.info(f"Deleted tag {tag_id}")
        return True

    def assign_tags_to_conversation(
        self,
        conversation_id: int,
        tag_names: List[str]
    ) -> Optional[List[Tag]]:
        """
        Assign tags to conversation by name.
        Creates tags if they don't exist.

        Args:
            conversation_id: Conversation ID
            tag_names: List of tag names to assign

        Returns:
            List of assigned Tag objects or None if conversation not found
        """
        conversation = self.db.query(Conversation).get(conversation_id)

        if not conversation:
            return None

        # Get Root tag
        root = self.db.query(Tag).filter(
            Tag.name == "Root",
            Tag.parent_id == None
        ).first()

        if not root:
            logger.error("Root tag not found")
            return None

        # Find or create tags
        tags = []
        for name in tag_names:
            if name in ["Root", "Uncategorized"]:
                continue

            tag = self.db.query(Tag).filter(Tag.name == name).first()

            if not tag:
                tag = Tag(name=name, parent_id=root.id)
                self.db.add(tag)
                try:
                    self.db.commit()
                    self.db.refresh(tag)
                except IntegrityError:
                    self.db.rollback()
                    tag = self.db.query(Tag).filter(
                        Tag.name == name,
                        Tag.parent_id == root.id
                    ).first()

            tags.append(tag)

        # Remove Uncategorized if present
        uncategorized = self.db.query(Tag).filter(
            Tag.name == "Uncategorized"
        ).first()

        if uncategorized and uncategorized in conversation.tags:
            conversation.tags.remove(uncategorized)

        # Assign tags
        conversation.tags = tags if tags else [uncategorized]
        self.db.commit()
        self.db.refresh(conversation)

        logger.info(f"Assigned {len(tags)} tags to conversation {conversation_id}")
        return [t for t in conversation.tags if t.name != "Uncategorized"]

    def remove_tag_from_conversation(
        self,
        conversation_id: int,
        tag_id: int
    ) -> Optional[List[Tag]]:
        """
        Remove tag from conversation.

        Args:
            conversation_id: Conversation ID
            tag_id: Tag ID to remove

        Returns:
            List of remaining Tag objects or None if not found
        """
        conversation = self.db.query(Conversation).get(conversation_id)
        tag = self.get_by_id(tag_id)

        if not conversation or not tag:
            return None

        if tag in conversation.tags:
            conversation.tags.remove(tag)

        # Always keep at least one tag
        if not conversation.tags:
            uncategorized = self.db.query(Tag).filter(
                Tag.name == "Uncategorized"
            ).first()
            if uncategorized:
                conversation.tags.append(uncategorized)

        self.db.commit()
        self.db.refresh(conversation)

        logger.info(f"Removed tag {tag_id} from conversation {conversation_id}")
        return [t for t in conversation.tags if t.name != "Uncategorized"]

    def get_conversations_by_tag(self, tag_id: int) -> Optional[List[Conversation]]:
        """
        Get all conversations with a specific tag.

        Args:
            tag_id: Tag ID

        Returns:
            List of Conversation objects or None if tag not found
        """
        tag = self.get_by_id(tag_id)

        if not tag:
            return None

        return tag.conversations
