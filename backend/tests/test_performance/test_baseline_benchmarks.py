"""
Performance Baseline Tests

Establishes performance baselines for the current system before HybridRAG migration.
These benchmarks help ensure that the HybridRAG implementation doesn't degrade
performance unacceptably.

Key metrics:
- API endpoint response times
- Database query performance
- List/search operation speed
- Memory usage patterns

Acceptable thresholds (to be refined based on actual measurements):
- Simple GET requests: < 100ms
- List operations: < 200ms
- Database writes: < 150ms
- HybridRAG can be 20% slower than legacy (vector search overhead)

These tests use pytest-benchmark markers but work without the plugin installed.
"""

import pytest
import time
from contextlib import contextmanager
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.main import app
from backend.database import Base
from backend.dependencies import get_db
from backend.models import Conversation, Speaker, TranscriptSegment, Tag


# Create in-memory test database
SQLALCHEMY_TEST_DATABASE_URL = "sqlite:///:memory:?cache=shared"
engine = create_engine(
    SQLALCHEMY_TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    """Override database dependency for testing"""
    db = TestingSessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# Override dependency
app.dependency_overrides[get_db] = override_get_db

# Create test client
client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_database():
    """Create fresh database for each test"""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


# ==============================================================================
# TIMING UTILITIES
# ==============================================================================

@contextmanager
def measure_time():
    """
    Context manager to measure execution time.

    Usage:
        with measure_time() as timer:
            # code to measure
            pass
        print(f"Took {timer.elapsed_ms}ms")
    """
    class Timer:
        def __init__(self):
            self.start = None
            self.end = None
            self.elapsed = None
            self.elapsed_ms = None

    timer = Timer()
    timer.start = time.time()
    yield timer
    timer.end = time.time()
    timer.elapsed = timer.end - timer.start
    timer.elapsed_ms = timer.elapsed * 1000


def assert_performance_acceptable(elapsed_ms: float, threshold_ms: float, operation: str):
    """
    Assert that operation completed within acceptable time.

    Args:
        elapsed_ms: Actual time taken in milliseconds
        threshold_ms: Maximum acceptable time in milliseconds
        operation: Description of the operation
    """
    assert elapsed_ms < threshold_ms, \
        f"{operation} took {elapsed_ms:.2f}ms (threshold: {threshold_ms}ms)"


# ==============================================================================
# API ENDPOINT PERFORMANCE BASELINES
# ==============================================================================

def test_api_root_performance():
    """Baseline: API root endpoint response time"""
    with measure_time() as timer:
        response = client.get("/")

    assert response.status_code == 200
    # Simple endpoint should be very fast
    assert_performance_acceptable(timer.elapsed_ms, 100, "GET /")

    print(f"\nBaseline: GET / took {timer.elapsed_ms:.2f}ms")


def test_health_check_performance():
    """Baseline: Health check endpoint response time"""
    with measure_time() as timer:
        response = client.get("/health")

    assert response.status_code == 200
    assert_performance_acceptable(timer.elapsed_ms, 100, "GET /health")

    print(f"\nBaseline: GET /health took {timer.elapsed_ms:.2f}ms")


def test_list_conversations_empty_performance():
    """Baseline: List conversations (empty) response time"""
    with measure_time() as timer:
        response = client.get("/conversations/")

    assert response.status_code == 200
    assert_performance_acceptable(timer.elapsed_ms, 150, "GET /conversations/ (empty)")

    print(f"\nBaseline: GET /conversations/ (empty) took {timer.elapsed_ms:.2f}ms")


def test_list_conversations_with_data_performance():
    """Baseline: List conversations with data response time"""
    # Create 10 test conversations
    db = TestingSessionLocal()
    try:
        for i in range(10):
            conv = Conversation(title=f"Test {i}", original_filename=f"test{i}.wav")
            db.add(conv)
        db.commit()
    finally:
        db.close()

    with measure_time() as timer:
        response = client.get("/conversations/")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 10

    assert_performance_acceptable(timer.elapsed_ms, 200, "GET /conversations/ (10 items)")

    print(f"\nBaseline: GET /conversations/ (10 items) took {timer.elapsed_ms:.2f}ms")


def test_get_single_conversation_performance():
    """Baseline: Get single conversation detail response time"""
    # Create conversation with speakers and segments
    db = TestingSessionLocal()
    try:
        conv = Conversation(title="Test", original_filename="test.wav")
        db.add(conv)
        db.commit()

        # Add speakers
        for i in range(3):
            speaker = Speaker(conversation_id=conv.id, original_name=f"SPEAKER_{i:02d}")
            db.add(speaker)
        db.commit()

        # Add segments
        speakers = db.query(Speaker).filter_by(conversation_id=conv.id).all()
        for i in range(20):
            segment = TranscriptSegment(
                conversation_id=conv.id,
                speaker_id=speakers[i % 3].id,
                text=f"Segment {i} text",
                start_time=f"{i}.0",
                end_time=f"{i+1}.0"
            )
            db.add(segment)
        db.commit()

        conv_id = conv.id
    finally:
        db.close()

    with measure_time() as timer:
        response = client.get(f"/conversations/{conv_id}")

    assert response.status_code == 200
    data = response.json()
    assert len(data["speakers"]) == 3
    assert len(data["transcript_segments"]) == 20

    assert_performance_acceptable(timer.elapsed_ms, 250, "GET /conversations/{id} (3 speakers, 20 segments)")

    print(f"\nBaseline: GET /conversations/{{id}} (3 speakers, 20 segments) took {timer.elapsed_ms:.2f}ms")


# ==============================================================================
# DATABASE OPERATION PERFORMANCE BASELINES
# ==============================================================================

def test_conversation_create_performance():
    """Baseline: Create conversation database operation"""
    db = TestingSessionLocal()
    try:
        with measure_time() as timer:
            conv = Conversation(title="Test", original_filename="test.wav")
            db.add(conv)
            db.commit()

        assert_performance_acceptable(timer.elapsed_ms, 150, "Create conversation")

        print(f"\nBaseline: Create conversation took {timer.elapsed_ms:.2f}ms")
    finally:
        db.close()


def test_bulk_insert_performance():
    """Baseline: Bulk insert segments performance"""
    db = TestingSessionLocal()
    try:
        # Create conversation and speaker
        conv = Conversation(title="Test", original_filename="test.wav")
        db.add(conv)
        db.commit()

        speaker = Speaker(conversation_id=conv.id, original_name="SPEAKER_00")
        db.add(speaker)
        db.commit()

        # Bulk insert 50 segments
        with measure_time() as timer:
            segments = [
                TranscriptSegment(
                    conversation_id=conv.id,
                    speaker_id=speaker.id,
                    text=f"Segment {i}",
                    start_time=f"{i}.0",
                    end_time=f"{i+1}.0"
                )
                for i in range(50)
            ]
            db.bulk_save_objects(segments)
            db.commit()

        assert_performance_acceptable(timer.elapsed_ms, 300, "Bulk insert 50 segments")

        print(f"\nBaseline: Bulk insert 50 segments took {timer.elapsed_ms:.2f}ms")
    finally:
        db.close()


def test_tag_operations_performance():
    """Baseline: Tag creation and assignment performance"""
    db = TestingSessionLocal()
    try:
        # Create conversation
        conv = Conversation(title="Test", original_filename="test.wav")
        db.add(conv)
        db.commit()

        # Create tag
        with measure_time() as tag_create_timer:
            tag = Tag(name="TestTag")
            db.add(tag)
            db.commit()

        assert_performance_acceptable(tag_create_timer.elapsed_ms, 100, "Create tag")
        print(f"\nBaseline: Create tag took {tag_create_timer.elapsed_ms:.2f}ms")

        # Assign tag to conversation
        with measure_time() as tag_assign_timer:
            conv.tags.append(tag)
            db.commit()

        assert_performance_acceptable(tag_assign_timer.elapsed_ms, 150, "Assign tag to conversation")
        print(f"Baseline: Assign tag took {tag_assign_timer.elapsed_ms:.2f}ms")

    finally:
        db.close()


# ==============================================================================
# PERFORMANCE BASELINE SUMMARY
# ==============================================================================
# Total performance tests: 9
#
# API Endpoints (6 tests):
# - GET / (root):                    < 100ms
# - GET /health:                     < 100ms
# - GET /conversations/ (empty):     < 150ms
# - GET /conversations/ (10 items):  < 200ms
# - GET /conversations/{id}:         < 250ms (20 segments, 3 speakers)
#
# Database Operations (3 tests):
# - Create conversation:             < 150ms
# - Bulk insert 50 segments:         < 300ms
# - Tag operations (create + assign): < 250ms combined
#
# These baselines serve as reference points for Phase 4-6 when implementing
# HybridRAG features. The vector search implementation should aim to stay
# within 20% of these baselines.
#
# How to use these baselines:
#
# 1. Run tests to establish current performance:
#    pytest tests/test_performance/ -v -s
#
# 2. After implementing HybridRAG features, compare:
#    - Legacy mode should match these baselines
#    - HybridRAG mode can be up to 20% slower (vector search overhead)
#
# 3. If performance degrades significantly:
#    - Profile the slow operations
#    - Optimize database queries
#    - Add indexes where needed
#    - Consider caching strategies
#
# 4. Document any intentional performance tradeoffs:
#    - Vector search accuracy vs speed
#    - Embedding generation overhead
#    - Storage vs computation tradeoffs
# ==============================================================================
