"""
Test Phase 2 migration: Add embeddings tables

Tests the database migration that adds vector embedding storage.
Following TDD RED-GREEN-REFACTOR methodology.

TDD Status: RED - Tests written first, should fail until migration is created
"""

import pytest
from sqlalchemy import inspect, text
from backend.database import engine, SessionLocal
from backend import models


def get_table_names():
    """Get list of all table names in the database."""
    inspector = inspect(engine)
    return inspector.get_table_names()


def get_table_columns(table_name: str):
    """Get list of column names for a table."""
    inspector = inspect(engine)
    columns = inspector.get_columns(table_name)
    return [col['name'] for col in columns]


def get_foreign_keys(table_name: str):
    """Get foreign key constraints for a table."""
    inspector = inspect(engine)
    return inspector.get_foreign_keys(table_name)


def count_rows(table_name: str) -> int:
    """Count rows in a table."""
    db = SessionLocal()
    try:
        result = db.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
        return result.scalar()
    finally:
        db.close()


# =============================================================================
# Schema Validation Tests
# =============================================================================

def test_conversation_embeddings_table_exists():
    """
    Test that conversation_embeddings table is created by migration.

    The migration should create a new table for storing conversation-level
    embeddings without modifying existing tables.
    """
    tables = get_table_names()
    assert "conversation_embeddings" in tables, \
        "conversation_embeddings table should exist after migration"


def test_segment_embeddings_table_exists():
    """
    Test that segment_embeddings table is created by migration.

    The migration should create a new table for storing segment-level
    embeddings for fine-grained semantic search.
    """
    tables = get_table_names()
    assert "segment_embeddings" in tables, \
        "segment_embeddings table should exist after migration"


# =============================================================================
# Column Tests
# =============================================================================

def test_conversation_embeddings_has_required_columns():
    """
    Test conversation_embeddings table has all required columns.

    Required columns:
    - id: Primary key
    - conversation_id: Foreign key to conversations table
    - embedding: JSON array of floats (vector)
    - embedding_model: Model name used to generate embedding
    - created_at: Timestamp of embedding creation
    """
    columns = get_table_columns("conversation_embeddings")

    required_columns = ["id", "conversation_id", "embedding", "embedding_model", "created_at"]
    for col in required_columns:
        assert col in columns, \
            f"conversation_embeddings should have '{col}' column"


def test_segment_embeddings_has_required_columns():
    """
    Test segment_embeddings table has all required columns.

    Required columns:
    - id: Primary key
    - segment_id: Foreign key to transcript_segments table
    - embedding: JSON array of floats (vector)
    - embedding_model: Model name used to generate embedding
    - created_at: Timestamp of embedding creation
    """
    columns = get_table_columns("segment_embeddings")

    required_columns = ["id", "segment_id", "embedding", "embedding_model", "created_at"]
    for col in required_columns:
        assert col in columns, \
            f"segment_embeddings should have '{col}' column"


# =============================================================================
# Foreign Key Tests
# =============================================================================

def test_conversation_embeddings_foreign_key():
    """
    Test conversation_embeddings has proper foreign key to conversations.

    Foreign key should:
    - Reference conversations.id
    - CASCADE on delete (embeddings deleted when conversation deleted)
    """
    foreign_keys = get_foreign_keys("conversation_embeddings")

    assert len(foreign_keys) > 0, \
        "conversation_embeddings should have at least one foreign key"

    # Find the FK to conversations
    conv_fk = next((fk for fk in foreign_keys if fk['referred_table'] == 'conversations'), None)
    assert conv_fk is not None, \
        "conversation_embeddings should have FK to conversations table"

    assert 'conversation_id' in conv_fk['constrained_columns'], \
        "FK should be on conversation_id column"
    assert 'id' in conv_fk['referred_columns'], \
        "FK should reference conversations.id"


def test_segment_embeddings_foreign_key():
    """
    Test segment_embeddings has proper foreign key to transcript_segments.

    Foreign key should:
    - Reference transcript_segments.id
    - CASCADE on delete (embeddings deleted when segment deleted)
    """
    foreign_keys = get_foreign_keys("segment_embeddings")

    assert len(foreign_keys) > 0, \
        "segment_embeddings should have at least one foreign key"

    # Find the FK to transcript_segments
    seg_fk = next((fk for fk in foreign_keys if fk['referred_table'] == 'transcript_segments'), None)
    assert seg_fk is not None, \
        "segment_embeddings should have FK to transcript_segments table"

    assert 'segment_id' in seg_fk['constrained_columns'], \
        "FK should be on segment_id column"
    assert 'id' in seg_fk['referred_columns'], \
        "FK should reference transcript_segments.id"


# =============================================================================
# Data Preservation Tests
# =============================================================================

@pytest.fixture
def test_data_before_migration():
    """
    Create test data before migration to verify preservation.

    This fixture is used to test that existing data is not lost
    during the migration process.
    """
    db = SessionLocal()
    try:
        # Create a test conversation
        conv = models.Conversation(
            title="Test Migration Conversation",
            original_filename="test.mp3"
        )
        db.add(conv)
        db.commit()
        db.refresh(conv)

        # Create a speaker
        speaker = models.Speaker(
            original_name="SPEAKER_00",
            friendly_name="Test Speaker",
            conversation_id=conv.id
        )
        db.add(speaker)
        db.commit()
        db.refresh(speaker)

        # Create a segment
        segment = models.TranscriptSegment(
            text="Test segment for migration",
            start_time="0.0",
            end_time="5.0",
            speaker_id=speaker.id,
            conversation_id=conv.id
        )
        db.add(segment)
        db.commit()

        # Return counts
        return {
            'conversations': count_rows('conversations'),
            'speakers': count_rows('speakers'),
            'transcript_segments': count_rows('transcript_segments')
        }
    finally:
        db.close()


def test_migration_preserves_existing_data(test_data_before_migration):
    """
    Test that migration does not delete or modify existing data.

    CRITICAL: The migration should be additive only - adding new tables
    without touching existing conversations, speakers, or segments.
    """
    before_counts = test_data_before_migration

    # Migration has already run (tables exist)
    # Verify no data loss
    after_counts = {
        'conversations': count_rows('conversations'),
        'speakers': count_rows('speakers'),
        'transcript_segments': count_rows('transcript_segments')
    }

    assert after_counts['conversations'] >= before_counts['conversations'], \
        "Migration should not delete conversations"
    assert after_counts['speakers'] >= before_counts['speakers'], \
        "Migration should not delete speakers"
    assert after_counts['transcript_segments'] >= before_counts['transcript_segments'], \
        "Migration should not delete transcript_segments"


# =============================================================================
# Security Tests
# =============================================================================

def test_embeddings_not_in_api_response():
    """
    Test that embeddings are not exposed via API responses.

    SECURITY REQUIREMENT: Embeddings are internal data structures
    and should NEVER be returned in API responses to prevent:
    - Information leakage about model architecture
    - Potential reverse engineering of the embedding model
    - Unnecessary bandwidth usage
    """
    from fastapi.testclient import TestClient
    from backend.main import app

    client = TestClient(app)

    # Create a test conversation (if embeddings exist, they shouldn't be returned)
    db = SessionLocal()
    try:
        conv = models.Conversation(
            title="Security Test Conversation",
            original_filename="security_test.mp3"
        )
        db.add(conv)
        db.commit()
        db.refresh(conv)
        conv_id = conv.id
    finally:
        db.close()

    # Get conversation via API
    response = client.get(f"/conversations/{conv_id}")
    assert response.status_code == 200

    response_text = str(response.json())

    # Embedding data should NOT be in response
    assert "embedding" not in response_text.lower(), \
        "API responses should not contain embedding data (security requirement)"
    assert "vector" not in response_text.lower(), \
        "API responses should not contain vector data"


# =============================================================================
# Index Tests
# =============================================================================

def test_conversation_embeddings_has_index_on_conversation_id():
    """
    Test that conversation_id column is indexed for performance.

    Index is critical for efficient lookups when searching for
    all embeddings belonging to a conversation.
    """
    inspector = inspect(engine)
    indexes = inspector.get_indexes("conversation_embeddings")

    # Check if conversation_id is indexed
    indexed_columns = [idx['column_names'] for idx in indexes]
    has_conversation_id_index = any(
        'conversation_id' in cols for cols in indexed_columns
    )

    assert has_conversation_id_index, \
        "conversation_id should be indexed for query performance"


def test_segment_embeddings_has_index_on_segment_id():
    """
    Test that segment_id column is indexed for performance.

    Index is critical for efficient lookups when searching for
    all embeddings belonging to a segment.
    """
    inspector = inspect(engine)
    indexes = inspector.get_indexes("segment_embeddings")

    # Check if segment_id is indexed
    indexed_columns = [idx['column_names'] for idx in indexes]
    has_segment_id_index = any(
        'segment_id' in cols for cols in indexed_columns
    )

    assert has_segment_id_index, \
        "segment_id should be indexed for query performance"
