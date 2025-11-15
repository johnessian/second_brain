"""
FastAPI dependency injection functions.

Provides reusable dependencies for database sessions, configuration, etc.
"""
from sqlalchemy.orm import Session
from typing import Generator
from backend.database import SessionLocal
from backend.config import settings


def get_db() -> Generator[Session, None, None]:
    """
    Database session dependency with modern exception handling.

    Yields a SQLAlchemy database session and ensures proper cleanup.
    Uses the modern FastAPI pattern (0.118.2+) for yield dependencies:
    - Exceptions are properly propagated to FastAPI handlers
    - Transactions are rolled back on errors
    - Sessions are always closed

    Yields:
        Session: SQLAlchemy database session
    """
    db = SessionLocal()
    try:
        yield db
    except Exception:
        # Rollback any pending transaction on error
        db.rollback()
        raise  # Re-raise exception for FastAPI to handle
    finally:
        # Always close the session
        db.close()


def get_settings():
    """
    Configuration dependency.

    Returns the global settings instance.

    Returns:
        Settings: Application settings
    """
    return settings
