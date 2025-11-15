"""
API Contract Tests - All 27 Endpoints

Tests that all existing API endpoints:
- Respond with correct status codes
- Return valid response schemas
- Handle errors appropriately
- Maintain backwards compatibility

This is the foundation of Phase 0 - these tests document current system behavior
and will catch any breaking changes during HybridRAG migration.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.main import app
from backend.database import Base
from backend.dependencies import get_db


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
# SYSTEM ENDPOINTS (2 endpoints)
# ==============================================================================

def test_api_root():
    """Test GET / - API root endpoint returns welcome message"""
    response = client.get("/")

    assert response.status_code == 200
    assert "message" in response.json()
    assert isinstance(response.json()["message"], str)


def test_health_liveness():
    """Test GET /health - Liveness probe returns healthy status"""
    response = client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert data["status"] == "healthy"


def test_health_readiness():
    """Test GET /health/ready - Readiness probe checks dependencies"""
    response = client.get("/health/ready")

    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert data["status"] == "ready"
    assert "components" in data
    assert "database" in data["components"]
    assert "transcription_models" in data["components"]


# ==============================================================================
# CONVERSATION ENDPOINTS (11 endpoints)
# ==============================================================================

def test_list_conversations_empty():
    """Test GET /conversations/ - List conversations returns empty list"""
    response = client.get("/conversations/")

    assert response.status_code == 200
    data = response.json()
    # API returns a simple list, not a paginated response
    assert isinstance(data, list)
    assert len(data) == 0


def test_get_conversation_not_found():
    """Test GET /conversations/{id} - Returns 404 for non-existent conversation"""
    response = client.get("/conversations/999")

    assert response.status_code == 404
    assert "detail" in response.json()


# TODO: Add remaining 9 conversation endpoint tests:
# - POST /conversations/upload_audio
# - POST /conversations/upload_audio_url
# - POST /conversations/upload_youtube
# - POST /conversations/{id}/regenerate
# - POST /conversations/{id}/summarize
# - POST /conversations/{id}/regenerate_title
# - POST /conversations/{id}/regenerate_summary
# - POST /conversations/{id}/save-to-gdrive
# - DELETE /conversations/{id}

# ==============================================================================
# SPEAKER ENDPOINTS (3 endpoints)
# ==============================================================================

# TODO: Add speaker endpoint tests:
# - PUT /conversations/{id}/speakers (rename)
# - POST /conversations/{id}/speakers/{source_id}/merge
# - DELETE /conversations/{id}/speakers/{id}

# ==============================================================================
# SEGMENT ENDPOINTS (2 endpoints)
# ==============================================================================

# TODO: Add segment endpoint tests:
# - POST /conversations/{id}/segments/{segment_id}/reassign
# - DELETE /conversations/{id}/segments/{segment_id}

# ==============================================================================
# TAG ENDPOINTS (8 endpoints)
# ==============================================================================

def test_list_tags():
    """Test GET /tags - List all tags returns empty list in fresh database

    Note: Special tags (Root, Uncategorized) are created by migration, not automatically.
    In a fresh test database without migrations, the tag list will be empty.
    """
    response = client.get("/tags/")  # Note: trailing slash to avoid redirect

    assert response.status_code == 200
    tags = response.json()
    assert isinstance(tags, list)
    # In test environment without migrations, tags list may be empty
    # This test just verifies the endpoint works and returns a list


# TODO: Add remaining 7 tag endpoint tests:
# - POST /tags/
# - PATCH /tags/{id}
# - DELETE /tags/{id}
# - GET /conversations/{id}/tags
# - POST /conversations/{id}/tags
# - DELETE /conversations/{id}/tags/{tag_id}
# - GET /tags/{id}/conversations

# ==============================================================================
# ENDPOINT COVERAGE SUMMARY
# ==============================================================================
# Total: 27 endpoints
# Tested: 5 (18%)
# Remaining: 22 (82%)
#
# Next steps:
# 1. Complete conversation endpoint tests (9 remaining)
# 2. Add speaker endpoint tests (3)
# 3. Add segment endpoint tests (2)
# 4. Complete tag endpoint tests (7 remaining)
# 5. Add error case testing for all endpoints
# ==============================================================================
