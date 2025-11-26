"""
Pytest configuration and shared fixtures for testing.
"""
import os
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

# Set environment variables before importing backend modules
# Use a named in-memory database so multiple connections can access it
os.environ["DATABASE_URL"] = "sqlite:///file:testdb?mode=memory&cache=shared&uri=true"
os.environ["HF_TOKEN"] = "test_token"
os.environ["OPENAI_API_KEY"] = "test_key"

from backend.database import Base, engine as app_engine
from backend.main import app
from backend.dependencies import get_db
from backend import models  # Import models to register with Base


# Test database - use same URL as app
TEST_DATABASE_URL = "sqlite:///file:testdb?mode=memory&cache=shared&uri=true"

# Create ALL tables on the app's engine at module load time.
# This ensures tables exist for tests that use SessionLocal directly
# (e.g., test files with their own db_session fixtures).
# Without this, those tests fail with "no such table" errors.
Base.metadata.create_all(bind=app_engine)


@pytest.fixture(scope="function")
def test_db():
    """
    Create a fresh test database session for each test function.

    Uses the shared app_engine to avoid table isolation issues.
    Truncates data after each test instead of dropping tables,
    which would break other tests using SessionLocal directly.

    Yields:
        Session: SQLAlchemy database session for testing
    """
    # Use the app's engine (tables already created at module load)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=app_engine)
    db = TestingSessionLocal()

    try:
        yield db
    finally:
        # Rollback any uncommitted changes
        db.rollback()

        # Truncate all tables instead of dropping them
        # This preserves tables for other tests while clearing data
        # Disable foreign key checks for SQLite to avoid constraint issues
        db.execute(text("PRAGMA foreign_keys = OFF"))
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(table.delete())
        db.execute(text("PRAGMA foreign_keys = ON"))
        db.commit()
        db.close()


@pytest.fixture(scope="function")
def client(test_db):
    """
    Create a test client with test database.

    Args:
        test_db: Test database session fixture

    Yields:
        TestClient: FastAPI test client
    """
    def override_get_db():
        try:
            yield test_db
        finally:
            pass  # Session cleanup handled by test_db fixture

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


# =============================================================================
# Test Utility Functions
# =============================================================================

def refresh_and_query(db_session, model):
    """
    Refresh database session and query a model.

    This utility function solves the session isolation issue where the test's
    database session doesn't see committed changes from middleware or background
    tasks that use independent SessionLocal() sessions.

    The db_session.expire_all() call forces SQLAlchemy to reload all instances
    from the database on next access, ensuring we see data committed by other
    sessions.

    Usage:
        # Instead of:
        errors = db_session.query(ErrorLog).all()

        # Use:
        errors = refresh_and_query(db_session, ErrorLog)

    Args:
        db_session: SQLAlchemy database session (from test fixture)
        model: SQLAlchemy model class to query

    Returns:
        list: All instances of the model from database

    See Also:
        - Phase 12 requirements in backend/docs/PHASE_9_PLUS_REQUIREMENTS.md
        - Session isolation issue documented in SESSION_HANDOFF_2025_01_17.md
    """
    db_session.expire_all()
    return db_session.query(model).all()
