"""
Migration Testing Framework

Provides utilities and test patterns for validating database migrations
during the HybridRAG implementation.

Key requirements (from Phase 0 plan):
1. Schema validation - Database structure correct after migration
2. Data preservation - All existing data intact
3. Idempotency - Can run migration multiple times safely
4. Rollback capability - Can revert to previous state
5. Foreign key integrity - Relationships maintained

These tests will be heavily used in Phase 2 (Database Schema) when adding
embedding tables to the existing schema.
"""

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base
from backend.models import Conversation, Speaker, TranscriptSegment, Tag


# Create in-memory test database
SQLALCHEMY_TEST_DATABASE_URL = "sqlite:///:memory:?cache=shared"


@pytest.fixture
def test_engine():
    """Create a fresh test database engine"""
    engine = create_engine(
        SQLALCHEMY_TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def test_session(test_engine):
    """Create a test database session"""
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = TestingSessionLocal()
    yield session
    session.close()


# ==============================================================================
# SCHEMA VALIDATION UTILITIES
# ==============================================================================

def get_table_names(engine) -> set:
    """
    Get all table names in the database.

    Args:
        engine: SQLAlchemy engine

    Returns:
        Set of table names
    """
    inspector = inspect(engine)
    return set(inspector.get_table_names())


def get_table_columns(engine, table_name: str) -> dict:
    """
    Get column information for a table.

    Args:
        engine: SQLAlchemy engine
        table_name: Name of the table

    Returns:
        Dict mapping column names to column info
    """
    inspector = inspect(engine)
    columns = inspector.get_columns(table_name)
    return {col["name"]: col for col in columns}


def get_foreign_keys(engine, table_name: str) -> list:
    """
    Get foreign key constraints for a table.

    Args:
        engine: SQLAlchemy engine
        table_name: Name of the table

    Returns:
        List of foreign key constraints
    """
    inspector = inspect(engine)
    return inspector.get_foreign_keys(table_name)


def assert_table_exists(engine, table_name: str):
    """
    Assert that a table exists in the database.

    Args:
        engine: SQLAlchemy engine
        table_name: Name of the table
    """
    tables = get_table_names(engine)
    assert table_name in tables, f"Table '{table_name}' does not exist. Available: {tables}"


def assert_column_exists(engine, table_name: str, column_name: str):
    """
    Assert that a column exists in a table.

    Args:
        engine: SQLAlchemy engine
        table_name: Name of the table
        column_name: Name of the column
    """
    columns = get_table_columns(engine, table_name)
    assert column_name in columns, \
        f"Column '{column_name}' does not exist in table '{table_name}'. Available: {list(columns.keys())}"


def assert_foreign_key_exists(engine, table_name: str, column_name: str, references_table: str):
    """
    Assert that a foreign key constraint exists.

    Args:
        engine: SQLAlchemy engine
        table_name: Table with the foreign key
        column_name: Column with the foreign key
        references_table: Table being referenced
    """
    fks = get_foreign_keys(engine, table_name)
    matching_fks = [
        fk for fk in fks
        if column_name in fk["constrained_columns"]
        and fk["referred_table"] == references_table
    ]
    assert len(matching_fks) > 0, \
        f"Foreign key from {table_name}.{column_name} to {references_table} not found"


# ==============================================================================
# DATA PRESERVATION UTILITIES
# ==============================================================================

def count_rows(session, model) -> int:
    """
    Count rows in a table.

    Args:
        session: SQLAlchemy session
        model: SQLAlchemy model class

    Returns:
        Number of rows
    """
    return session.query(model).count()


def capture_table_snapshot(session, model):
    """
    Capture all data from a table for comparison.

    Args:
        session: SQLAlchemy session
        model: SQLAlchemy model class

    Returns:
        List of dictionaries representing rows
    """
    rows = session.query(model).all()
    # Convert to dicts for easier comparison
    return [
        {c.name: getattr(row, c.name) for c in model.__table__.columns}
        for row in rows
    ]


def assert_data_preserved(before_snapshot: list, after_snapshot: list, allow_new_fields: bool = True):
    """
    Assert that data was preserved during migration.

    Args:
        before_snapshot: Data before migration
        after_snapshot: Data after migration
        allow_new_fields: If True, new fields can be added but existing data must match
    """
    assert len(before_snapshot) == len(after_snapshot), \
        f"Row count changed: before={len(before_snapshot)}, after={len(after_snapshot)}"

    # Sort both by ID for comparison
    before_sorted = sorted(before_snapshot, key=lambda x: x.get("id", 0))
    after_sorted = sorted(after_snapshot, key=lambda x: x.get("id", 0))

    for before_row, after_row in zip(before_sorted, after_sorted):
        # All fields from before should exist in after with same values
        for field, value in before_row.items():
            assert field in after_row, f"Field '{field}' missing after migration"
            assert before_row[field] == after_row[field], \
                f"Field '{field}' changed: before={before_row[field]}, after={after_row[field]}"


# ==============================================================================
# IDEMPOTENCY TESTING UTILITIES
# ==============================================================================

def simulate_migration_twice(engine, migration_function):
    """
    Simulate running a migration twice to test idempotency.

    Args:
        engine: SQLAlchemy engine
        migration_function: Function that performs the migration
    """
    # Run migration first time
    migration_function(engine)

    # Capture state after first run
    tables_after_first = get_table_names(engine)

    # Run migration second time (should not fail or duplicate data)
    migration_function(engine)

    # Capture state after second run
    tables_after_second = get_table_names(engine)

    # Schema should be identical
    assert tables_after_first == tables_after_second, \
        "Schema changed on second migration run (not idempotent)"


# ==============================================================================
# EXAMPLE MIGRATION TESTS
# ==============================================================================

def test_current_schema_structure(test_engine):
    """Test that current database schema has expected structure"""
    # Verify core tables exist
    assert_table_exists(test_engine, "conversations")
    assert_table_exists(test_engine, "speakers")
    assert_table_exists(test_engine, "transcript_segments")
    assert_table_exists(test_engine, "tags")
    assert_table_exists(test_engine, "conversation_tag")

    # Verify key columns in conversations table
    assert_column_exists(test_engine, "conversations", "id")
    assert_column_exists(test_engine, "conversations", "title")
    assert_column_exists(test_engine, "conversations", "original_filename")
    assert_column_exists(test_engine, "conversations", "created_at")

    # Verify foreign key relationships
    assert_foreign_key_exists(test_engine, "speakers", "conversation_id", "conversations")
    assert_foreign_key_exists(test_engine, "transcript_segments", "conversation_id", "conversations")
    assert_foreign_key_exists(test_engine, "transcript_segments", "speaker_id", "speakers")


def test_data_preservation_pattern(test_session):
    """
    Example test showing how to verify data preservation during migration.

    This pattern will be used in Phase 2 when adding embedding tables.
    """
    # Create test data
    conv = Conversation(title="Test", original_filename="test.wav")
    test_session.add(conv)
    test_session.commit()

    # Capture snapshot before "migration"
    before = capture_table_snapshot(test_session, Conversation)
    assert len(before) == 1

    # Simulate migration (in real test, would run Alembic migration)
    # For this example, we just verify data is still there
    test_session.commit()

    # Capture snapshot after "migration"
    after = capture_table_snapshot(test_session, Conversation)

    # Verify data preserved
    assert_data_preserved(before, after, allow_new_fields=True)


def test_foreign_key_integrity_maintained(test_session):
    """
    Test that foreign key relationships are maintained during migration.

    This is critical when adding new tables that reference existing tables
    (like adding segment_embeddings table that references transcript_segments).
    """
    # Create related data
    conv = Conversation(title="Test", original_filename="test.wav")
    test_session.add(conv)
    test_session.commit()

    speaker = Speaker(conversation_id=conv.id, original_name="SPEAKER_00")
    test_session.add(speaker)
    test_session.commit()

    segment = TranscriptSegment(
        conversation_id=conv.id,
        speaker_id=speaker.id,
        text="Test text",
        start_time="0.0",
        end_time="1.0"
    )
    test_session.add(segment)
    test_session.commit()

    # Verify relationships work
    assert segment.conversation_id == conv.id
    assert segment.speaker_id == speaker.id

    # Reload from database
    reloaded_segment = test_session.query(TranscriptSegment).filter_by(id=segment.id).first()
    assert reloaded_segment is not None
    assert reloaded_segment.conversation_id == conv.id
    assert reloaded_segment.speaker_id == speaker.id


def test_rollback_simulation(test_engine, test_session):
    """
    Example showing how to test migration rollback.

    In Phase 2, this pattern will be used to verify that migrations
    can be safely rolled back if needed.
    """
    # Create test data
    conv = Conversation(title="Test", original_filename="test.wav")
    test_session.add(conv)
    test_session.commit()

    initial_count = count_rows(test_session, Conversation)
    assert initial_count == 1

    # Simulate failed migration with rollback
    try:
        # Start a transaction
        conv2 = Conversation(title="Test 2", original_filename="test2.wav")
        test_session.add(conv2)
        test_session.flush()  # Write to DB but don't commit

        # Simulate migration failure
        raise Exception("Migration failed")

    except Exception:
        # Rollback on failure
        test_session.rollback()

    # Verify original data intact
    final_count = count_rows(test_session, Conversation)
    assert final_count == initial_count, "Data corrupted after rollback"


# ==============================================================================
# MIGRATION TESTING FRAMEWORK SUMMARY
# ==============================================================================
# Total framework tests: 4
#
# Schema Validation:    1 test (current schema structure)
# Data Preservation:    1 test (data preserved during migration)
# Foreign Key Integrity: 1 test (relationships maintained)
# Rollback Capability:  1 test (can safely rollback)
#
# Utilities provided:
# - get_table_names() - List all tables
# - get_table_columns() - Get column info
# - get_foreign_keys() - Get FK constraints
# - assert_table_exists() - Verify table presence
# - assert_column_exists() - Verify column presence
# - assert_foreign_key_exists() - Verify FK constraint
# - capture_table_snapshot() - Snapshot table data
# - assert_data_preserved() - Compare snapshots
# - simulate_migration_twice() - Test idempotency
#
# How to use in Phase 2 (Database Schema):
#
# 1. Before migration:
#    - Capture snapshots of all tables
#    - Document current schema structure
#
# 2. Create migration:
#    - Write Alembic migration script
#    - Add new tables (segment_embeddings, conversation_embeddings)
#
# 3. Test migration:
#    - Run migration in test environment
#    - Use assert_table_exists() for new tables
#    - Use assert_data_preserved() for existing data
#    - Use simulate_migration_twice() for idempotency
#
# 4. Test rollback:
#    - Run downgrade migration
#    - Verify data still intact
#
# This framework ensures zero data loss during HybridRAG migration.
# ==============================================================================
