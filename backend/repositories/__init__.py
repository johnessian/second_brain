"""
Repository layer for data access abstraction.

Phase 13 Week 4: Repository Pattern Architecture

This package provides repository interfaces and implementations for
clean separation between business logic (services) and data access.

Benefits:
- Single Responsibility: Services handle business logic, repos handle data access
- Testability: Easy to mock repositories for unit testing
- Flexibility: Can swap underlying data storage without changing services
- Consistency: Standard CRUD interface across all entities
"""

from backend.repositories.base import BaseRepository
from backend.repositories.conversation_repository import ConversationRepository
from backend.repositories.speaker_repository import SpeakerRepository
from backend.repositories.segment_repository import SegmentRepository
from backend.repositories.tag_repository import TagRepository

__all__ = [
    "BaseRepository",
    "ConversationRepository",
    "SpeakerRepository",
    "SegmentRepository",
    "TagRepository",
]
