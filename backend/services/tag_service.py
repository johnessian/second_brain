"""
Tag service for managing hierarchical tags.

Handles tag CRUD operations, tag assignments to conversations,
and tag hierarchy management.

Phase 13 Week 4: Refactored to use Repository Pattern.
"""
from sqlalchemy.orm import Session
from typing import Optional, List
import logging
import re

from backend.models import Tag, Conversation
from backend.repositories.tag_repository import TagRepository
from backend.events import publish_event, EventTypes

logger = logging.getLogger(__name__)


class TagService:
    """Business logic for tag management."""

    def __init__(
        self,
        db: Session,
        tag_repo: Optional[TagRepository] = None
    ):
        """
        Initialize TagService with database session and optional repository.

        Args:
            db: SQLAlchemy database session
            tag_repo: Optional TagRepository (created if not provided)
        """
        self.db = db
        self.tag_repo = tag_repo or TagRepository(db)

    def get_all(self) -> List[Tag]:
        """
        Get all tags.

        Returns:
            List of all Tag objects
        """
        return self.tag_repo.get_all()

    def get_by_id(self, tag_id: int) -> Optional[Tag]:
        """
        Get tag by ID.

        Args:
            tag_id: Tag ID

        Returns:
            Tag object or None if not found
        """
        return self.tag_repo.get_by_id(tag_id)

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
            root = self.tag_repo.get_root_tag()
            if root:
                parent_id = root.id

        tag = self.tag_repo.create_tag(name, parent_id)
        if tag:
            self.tag_repo.commit()
            self.tag_repo.refresh(tag)
            logger.info(f"Created tag: {name} (ID: {tag.id})")

            # Emit event
            publish_event(
                EventTypes.TAG_CREATED,
                id=tag.id,
                name=tag.name,
                parent_id=tag.parent_id
            )

            return tag
        else:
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
        tag = self.tag_repo.get_by_id(tag_id)

        if not tag:
            return None

        if tag.is_special:
            logger.warning(f"Cannot modify special tag: {tag.name}")
            return None

        if name:
            if not re.match(r'^[A-Za-z0-9_-]+$', name):
                logger.warning(f"Invalid tag name: {name}")
                return None
            tag = self.tag_repo.update_name(tag, name)
            if not tag:
                logger.warning(f"Tag name already exists at this level")
                return None

        if parent_id is not None:
            tag = self.tag_repo.update_parent(tag, parent_id)

        self.tag_repo.commit()
        self.tag_repo.refresh(tag)
        logger.info(f"Updated tag {tag_id}")

        # Emit event
        publish_event(
            EventTypes.TAG_UPDATED,
            id=tag.id,
            name=tag.name,
            parent_id=tag.parent_id
        )

        return tag

    def delete_tag(self, tag_id: int) -> bool:
        """
        Delete tag if it has no children or conversations.

        Args:
            tag_id: Tag ID

        Returns:
            True if deleted, False if cannot delete
        """
        tag = self.tag_repo.get_by_id(tag_id)

        if not tag:
            return False

        if tag.is_special:
            logger.warning(f"Cannot delete special tag: {tag.name}")
            return False

        if self.tag_repo.has_children(tag_id):
            logger.warning(f"Cannot delete tag with children: {tag.name}")
            return False

        if self.tag_repo.has_conversations(tag):
            logger.warning(f"Cannot delete tag with conversations: {tag.name}")
            return False

        tag_name = tag.name
        self.tag_repo.delete(tag)
        self.tag_repo.commit()

        logger.info(f"Deleted tag {tag_id}")

        # Emit event
        publish_event(
            EventTypes.TAG_DELETED,
            id=tag_id,
            name=tag_name
        )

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
        conversation = self.tag_repo.get_conversation(conversation_id)

        if not conversation:
            return None

        # Get Root tag
        root = self.tag_repo.get_root_tag()

        if not root:
            logger.error("Root tag not found")
            return None

        # Find or create tags
        tags = []
        for name in tag_names:
            if name in ["Root", "Uncategorized"]:
                continue

            tag = self.tag_repo.get_by_name(name)

            if not tag:
                tag = self.tag_repo.create_tag(name, root.id)
                if tag:
                    self.tag_repo.commit()
                    self.tag_repo.refresh(tag)
                else:
                    # Tag might have been created by another process
                    tag = self.tag_repo.get_by_name_and_parent(name, root.id)

            if tag:
                tags.append(tag)

        # Remove Uncategorized if present
        uncategorized = self.tag_repo.get_uncategorized_tag()

        if uncategorized and uncategorized in conversation.tags:
            self.tag_repo.remove_tag_from_conversation(conversation, uncategorized)

        # Assign tags
        if tags:
            self.tag_repo.assign_tags_to_conversation(conversation, tags)
        else:
            self.tag_repo.assign_tags_to_conversation(
                conversation,
                [uncategorized] if uncategorized else []
            )

        self.tag_repo.commit()
        self.tag_repo.refresh(conversation)

        logger.info(f"Assigned {len(tags)} tags to conversation {conversation_id}")

        # Emit event
        publish_event(
            EventTypes.TAG_ASSIGNED,
            conversation_id=conversation_id,
            tag_ids=[t.id for t in tags],
            tag_names=[t.name for t in tags]
        )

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
        conversation = self.tag_repo.get_conversation(conversation_id)
        tag = self.tag_repo.get_by_id(tag_id)

        if not conversation or not tag:
            return None

        self.tag_repo.remove_tag_from_conversation(conversation, tag)

        # Always keep at least one tag
        if not conversation.tags:
            uncategorized = self.tag_repo.get_uncategorized_tag()
            if uncategorized:
                self.tag_repo.add_tag_to_conversation(conversation, uncategorized)

        self.tag_repo.commit()
        self.tag_repo.refresh(conversation)

        logger.info(f"Removed tag {tag_id} from conversation {conversation_id}")

        # Emit event
        publish_event(
            EventTypes.TAG_REMOVED,
            conversation_id=conversation_id,
            tag_id=tag_id
        )

        return [t for t in conversation.tags if t.name != "Uncategorized"]

    def get_conversations_by_tag(self, tag_id: int) -> Optional[List[Conversation]]:
        """
        Get all conversations with a specific tag.

        Args:
            tag_id: Tag ID

        Returns:
            List of Conversation objects or None if tag not found
        """
        tag = self.tag_repo.get_by_id(tag_id)

        if not tag:
            return None

        return tag.conversations
