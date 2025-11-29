"""
Base repository interface and implementation.

Phase 13 Week 4: Repository Pattern Architecture

Provides a generic base repository with common CRUD operations.
All entity-specific repositories inherit from this base.
"""

from abc import ABC, abstractmethod
from typing import Generic, TypeVar, Optional, List, Type
from sqlalchemy.orm import Session

T = TypeVar('T')


class BaseRepository(ABC, Generic[T]):
    """
    Abstract base repository defining the standard interface for data access.

    All entity repositories must implement these methods to ensure
    consistent data access patterns across the application.

    Type Parameters:
        T: The entity type this repository manages

    Attributes:
        db: SQLAlchemy database session
        model_class: The SQLAlchemy model class for this repository
    """

    def __init__(self, db: Session, model_class: Type[T]):
        """
        Initialize the repository with a database session.

        Args:
            db: SQLAlchemy database session
            model_class: The model class this repository manages
        """
        self.db = db
        self.model_class = model_class

    def get_by_id(self, id: int) -> Optional[T]:
        """
        Retrieve an entity by its primary key.

        Args:
            id: The primary key of the entity

        Returns:
            The entity if found, None otherwise
        """
        return self.db.query(self.model_class).filter(
            self.model_class.id == id
        ).first()

    def get_all(self, skip: int = 0, limit: int = 100) -> List[T]:
        """
        Retrieve all entities with pagination.

        Args:
            skip: Number of records to skip (for pagination)
            limit: Maximum number of records to return

        Returns:
            List of entities
        """
        return self.db.query(self.model_class).offset(skip).limit(limit).all()

    def create(self, entity: T) -> T:
        """
        Create a new entity in the database.

        Args:
            entity: The entity to create

        Returns:
            The created entity with ID populated
        """
        self.db.add(entity)
        self.db.flush()  # Flush to get the ID without committing
        return entity

    def update(self, entity: T) -> T:
        """
        Update an existing entity.

        Args:
            entity: The entity with updated values

        Returns:
            The updated entity
        """
        self.db.flush()
        return entity

    def delete(self, entity: T) -> bool:
        """
        Delete an entity from the database.

        Args:
            entity: The entity to delete

        Returns:
            True if deleted successfully
        """
        self.db.delete(entity)
        self.db.flush()
        return True

    def delete_by_id(self, id: int) -> bool:
        """
        Delete an entity by its primary key.

        Args:
            id: The primary key of the entity to delete

        Returns:
            True if deleted, False if not found
        """
        entity = self.get_by_id(id)
        if entity:
            return self.delete(entity)
        return False

    def count(self) -> int:
        """
        Count total number of entities.

        Returns:
            Total count of entities
        """
        return self.db.query(self.model_class).count()

    def exists(self, id: int) -> bool:
        """
        Check if an entity with the given ID exists.

        Args:
            id: The primary key to check

        Returns:
            True if exists, False otherwise
        """
        return self.db.query(
            self.db.query(self.model_class).filter(
                self.model_class.id == id
            ).exists()
        ).scalar()

    def commit(self) -> None:
        """Commit the current transaction."""
        self.db.commit()

    def rollback(self) -> None:
        """Rollback the current transaction."""
        self.db.rollback()

    def refresh(self, entity: T) -> T:
        """
        Refresh entity state from database.

        Args:
            entity: The entity to refresh

        Returns:
            The refreshed entity
        """
        self.db.refresh(entity)
        return entity
