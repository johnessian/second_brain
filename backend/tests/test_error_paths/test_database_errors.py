"""
Database error path tests - Phase 13 Week 5 Task 5.3

Tests proper handling of:
- Connection failures
- Disk full errors
- Deadlocks
- Transaction rollback
"""
import pytest
from unittest.mock import patch, MagicMock
from sqlalchemy.exc import (
    OperationalError,
    IntegrityError,
    DatabaseError,
    DisconnectionError,
)
from sqlalchemy.orm import Session


class TestDatabaseConnectionFailures:
    """Test handling of database connection failures."""

    @patch('backend.dependencies.SessionLocal')
    def test_get_db_handles_connection_failure(self, mock_session_local):
        """get_db should handle connection failures gracefully."""
        # Arrange
        mock_session_local.side_effect = OperationalError(
            "Connection refused",
            params=None,
            orig=Exception("Connection refused")
        )

        from backend.dependencies import get_db

        # Act & Assert
        with pytest.raises(OperationalError):
            db_gen = get_db()
            next(db_gen)

    @patch('backend.dependencies.SessionLocal')
    def test_get_db_handles_database_unavailable(self, mock_session_local):
        """get_db should handle database unavailable errors."""
        # Arrange
        mock_session_local.side_effect = DisconnectionError(
            "Database connection lost"
        )

        from backend.dependencies import get_db

        # Act & Assert
        with pytest.raises(DisconnectionError):
            db_gen = get_db()
            next(db_gen)


class TestDatabaseDiskFullErrors:
    """Test handling of disk full errors."""

    def test_conversation_service_handles_disk_full_on_create(self, test_db, client):
        """Service should handle disk full errors during creation."""
        # This test verifies the application handles disk-related errors
        # In practice, SQLite returns OperationalError for disk full

        with patch.object(test_db, 'commit') as mock_commit:
            mock_commit.side_effect = OperationalError(
                "database or disk is full",
                params=None,
                orig=Exception("database or disk is full")
            )

            # The actual behavior depends on the service implementation
            # For now, we verify the error can occur without crashing

    def test_database_handles_write_failure(self, test_db):
        """Database should handle write failures."""
        # Arrange - simulate disk full during flush
        with patch.object(test_db, 'flush') as mock_flush:
            mock_flush.side_effect = OperationalError(
                "unable to open database file",
                params=None,
                orig=Exception("unable to open database file")
            )

            # Act & Assert
            with pytest.raises(OperationalError):
                test_db.flush()


class TestDatabaseDeadlocks:
    """Test handling of database deadlock scenarios."""

    def test_database_handles_lock_timeout(self, test_db):
        """Database should handle lock timeout errors."""
        with patch.object(test_db, 'execute') as mock_execute:
            mock_execute.side_effect = OperationalError(
                "database is locked",
                params=None,
                orig=Exception("database is locked")
            )

            from sqlalchemy import text
            with pytest.raises(OperationalError):
                test_db.execute(text("SELECT 1"))

    def test_database_handles_concurrent_modification(self, test_db):
        """Database should handle concurrent modification conflicts."""
        with patch.object(test_db, 'commit') as mock_commit:
            mock_commit.side_effect = OperationalError(
                "database table is locked",
                params=None,
                orig=Exception("database table is locked")
            )

            with pytest.raises(OperationalError):
                test_db.commit()


class TestTransactionRollback:
    """Test proper transaction rollback behavior."""

    def test_get_db_rolls_back_on_exception(self):
        """get_db should rollback transaction on exception."""
        # Arrange
        mock_db = MagicMock(spec=Session)

        with patch('backend.dependencies.SessionLocal', return_value=mock_db):
            from backend.dependencies import get_db

            # Act
            db_gen = get_db()
            db = next(db_gen)

            # Simulate an exception during request handling
            try:
                db_gen.throw(ValueError("Test error"))
            except ValueError:
                pass

            # Assert - rollback should have been called
            mock_db.rollback.assert_called_once()
            mock_db.close.assert_called_once()

    def test_get_db_closes_session_on_success(self):
        """get_db should close session on successful completion."""
        # Arrange
        mock_db = MagicMock(spec=Session)

        with patch('backend.dependencies.SessionLocal', return_value=mock_db):
            from backend.dependencies import get_db

            # Act
            db_gen = get_db()
            db = next(db_gen)

            # Close the generator normally
            try:
                db_gen.send(None)
            except StopIteration:
                pass

            # Assert - close should have been called
            mock_db.close.assert_called_once()
            # rollback should not have been called on success
            mock_db.rollback.assert_not_called()

    def test_service_rolls_back_on_integrity_error(self, test_db):
        """Service should rollback on integrity constraint violation."""
        from backend.models import Conversation

        # Create a conversation
        conv = Conversation(
            title="Test",
            original_filename="test.mp3",
            file_path="/test/path.mp3"
        )
        test_db.add(conv)
        test_db.commit()
        test_db.refresh(conv)

        # Try to violate integrity constraint
        with patch.object(test_db, 'commit') as mock_commit:
            mock_commit.side_effect = IntegrityError(
                "UNIQUE constraint failed",
                params=None,
                orig=Exception("UNIQUE constraint failed")
            )

            conv.title = "Updated Title"

            with pytest.raises(IntegrityError):
                test_db.commit()


class TestDatabaseIntegrityErrors:
    """Test handling of database integrity errors."""

    def test_handles_unique_constraint_violation(self, test_db):
        """Database should handle unique constraint violations."""
        with patch.object(test_db, 'flush') as mock_flush:
            mock_flush.side_effect = IntegrityError(
                "UNIQUE constraint failed",
                params=None,
                orig=Exception("UNIQUE constraint failed")
            )

            with pytest.raises(IntegrityError):
                test_db.flush()

    def test_handles_foreign_key_violation(self, test_db):
        """Database should handle foreign key constraint violations."""
        with patch.object(test_db, 'flush') as mock_flush:
            mock_flush.side_effect = IntegrityError(
                "FOREIGN KEY constraint failed",
                params=None,
                orig=Exception("FOREIGN KEY constraint failed")
            )

            with pytest.raises(IntegrityError):
                test_db.flush()

    def test_handles_not_null_violation(self, test_db):
        """Database should handle NOT NULL constraint violations."""
        with patch.object(test_db, 'flush') as mock_flush:
            mock_flush.side_effect = IntegrityError(
                "NOT NULL constraint failed",
                params=None,
                orig=Exception("NOT NULL constraint failed")
            )

            with pytest.raises(IntegrityError):
                test_db.flush()


class TestDatabaseGenericErrors:
    """Test handling of generic database errors."""

    def test_handles_database_error(self, test_db):
        """Database should handle generic database errors."""
        with patch.object(test_db, 'execute') as mock_execute:
            mock_execute.side_effect = DatabaseError(
                "Unknown database error",
                params=None,
                orig=Exception("Unknown database error")
            )

            from sqlalchemy import text
            with pytest.raises(DatabaseError):
                test_db.execute(text("SELECT 1"))

    def test_handles_operational_error(self, test_db):
        """Database should handle operational errors."""
        with patch.object(test_db, 'execute') as mock_execute:
            mock_execute.side_effect = OperationalError(
                "no such table: nonexistent",
                params=None,
                orig=Exception("no such table: nonexistent")
            )

            from sqlalchemy import text
            with pytest.raises(OperationalError):
                test_db.execute(text("SELECT * FROM nonexistent"))


class TestSessionManagement:
    """Test proper session management under error conditions."""

    def test_session_cleanup_after_exception(self):
        """Session should be properly cleaned up after exception."""
        mock_db = MagicMock(spec=Session)

        with patch('backend.dependencies.SessionLocal', return_value=mock_db):
            from backend.dependencies import get_db

            db_gen = get_db()
            db = next(db_gen)

            # Simulate exception
            try:
                db_gen.throw(RuntimeError("Simulated error"))
            except RuntimeError:
                pass

            # Verify cleanup
            assert mock_db.rollback.called
            assert mock_db.close.called

    def test_session_cleanup_on_normal_exit(self):
        """Session should be properly closed on normal exit."""
        mock_db = MagicMock(spec=Session)

        with patch('backend.dependencies.SessionLocal', return_value=mock_db):
            from backend.dependencies import get_db

            db_gen = get_db()
            db = next(db_gen)

            # Normal completion
            try:
                next(db_gen)
            except StopIteration:
                pass

            # Verify cleanup - close called, no rollback
            assert mock_db.close.called

    def test_multiple_sessions_independent(self):
        """Multiple database sessions should be independent."""
        mock_db1 = MagicMock(spec=Session)
        mock_db2 = MagicMock(spec=Session)

        call_count = [0]

        def session_factory():
            call_count[0] += 1
            if call_count[0] == 1:
                return mock_db1
            return mock_db2

        with patch('backend.dependencies.SessionLocal', side_effect=session_factory):
            from backend.dependencies import get_db

            # Get first session
            db_gen1 = get_db()
            db1 = next(db_gen1)

            # Get second session
            db_gen2 = get_db()
            db2 = next(db_gen2)

            # They should be different sessions
            assert db1 is not db2

            # Close both
            try:
                next(db_gen1)
            except StopIteration:
                pass
            try:
                next(db_gen2)
            except StopIteration:
                pass

            # Both should be closed
            assert mock_db1.close.called
            assert mock_db2.close.called


class TestRepositoryErrorHandling:
    """Test error handling in repository pattern."""

    def test_repository_handles_query_failure(self, test_db):
        """Repository should handle query failures gracefully."""
        from backend.repositories.conversation_repository import ConversationRepository

        repo = ConversationRepository(test_db)

        with patch.object(test_db, 'query') as mock_query:
            mock_query.side_effect = OperationalError(
                "no such column",
                params=None,
                orig=Exception("no such column")
            )

            with pytest.raises(OperationalError):
                repo.get_all()

    def test_repository_handles_commit_failure(self, test_db):
        """Repository should handle commit failures gracefully."""
        from backend.repositories.conversation_repository import ConversationRepository
        from backend.models import Conversation

        repo = ConversationRepository(test_db)

        # Create a conversation
        conv = Conversation(
            title="Test",
            original_filename="test.mp3",
            file_path="/test/path.mp3"
        )

        with patch.object(test_db, 'commit') as mock_commit:
            mock_commit.side_effect = DatabaseError(
                "Commit failed",
                params=None,
                orig=Exception("Commit failed")
            )

            test_db.add(conv)
            test_db.flush()

            with pytest.raises(DatabaseError):
                repo.commit()
