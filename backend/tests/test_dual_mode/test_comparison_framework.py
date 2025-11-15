"""
Dual-Mode Comparison Framework

Provides infrastructure for testing both legacy and HybridRAG modes side-by-side
to ensure feature parity during migration.

Key concepts:
- Feature flags control which mode is active (HYBRIDRAG_ENABLED env var)
- Comparison tests run same operations in both modes
- Results should be equivalent (or HybridRAG should be better)
- Helps catch regressions during migration

Usage in later phases:
1. Set HYBRIDRAG_ENABLED=false to test legacy mode
2. Set HYBRIDRAG_ENABLED=true to test HybridRAG mode
3. Use comparison helpers to verify feature parity
"""

import pytest
import os
from typing import Any, Dict
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.main import app
from backend.database import Base
from backend.dependencies import get_db
from backend.config import settings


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
# MODE DETECTION HELPERS
# ==============================================================================

def get_current_mode() -> str:
    """
    Get the current operational mode.

    Returns:
        "legacy" or "hybridrag"
    """
    # Check environment variable (this will be used in Phase 1)
    mode_enabled = os.getenv("HYBRIDRAG_ENABLED", "false").lower() == "true"
    return "hybridrag" if mode_enabled else "legacy"


def is_hybridrag_mode() -> bool:
    """
    Check if HybridRAG mode is enabled.

    Returns:
        True if HybridRAG mode, False if legacy mode
    """
    return get_current_mode() == "hybridrag"


# ==============================================================================
# COMPARISON ASSERTION HELPERS
# ==============================================================================

def assert_conversation_lists_equivalent(
    legacy_conversations: list,
    hybridrag_conversations: list,
    allow_additional_fields: bool = True
):
    """
    Assert that two conversation lists are equivalent.

    Args:
        legacy_conversations: List from legacy mode
        hybridrag_conversations: List from HybridRAG mode
        allow_additional_fields: If True, HybridRAG can have extra fields
    """
    # Same number of conversations
    assert len(legacy_conversations) == len(hybridrag_conversations), \
        f"Different number of conversations: legacy={len(legacy_conversations)}, hybridrag={len(hybridrag_conversations)}"

    # Sort both by ID for comparison
    legacy_sorted = sorted(legacy_conversations, key=lambda x: x.get("id", 0))
    hybridrag_sorted = sorted(hybridrag_conversations, key=lambda x: x.get("id", 0))

    # Compare each conversation
    for legacy, hybridrag in zip(legacy_sorted, hybridrag_sorted):
        assert legacy["id"] == hybridrag["id"], "Conversation IDs don't match"
        assert legacy["title"] == hybridrag["title"], f"Titles don't match for conversation {legacy['id']}"
        assert legacy["original_filename"] == hybridrag["original_filename"]

        if allow_additional_fields:
            # HybridRAG mode may have additional fields (e.g., embedding_count, search_rank)
            # Just verify core fields match
            pass
        else:
            # Strict comparison - all fields must match
            assert legacy == hybridrag


def assert_response_schemas_compatible(
    legacy_response: Dict[str, Any],
    hybridrag_response: Dict[str, Any],
    required_fields: list = None
):
    """
    Assert that response schemas are compatible between modes.

    Args:
        legacy_response: Response from legacy mode
        hybridrag_response: Response from HybridRAG mode
        required_fields: List of field names that must be present in both
    """
    if required_fields:
        for field in required_fields:
            assert field in legacy_response, f"Required field '{field}' missing in legacy response"
            assert field in hybridrag_response, f"Required field '{field}' missing in HybridRAG response"

    # All legacy fields should be in HybridRAG response (backwards compatibility)
    for field in legacy_response.keys():
        assert field in hybridrag_response, \
            f"Legacy field '{field}' not in HybridRAG response (breaking backwards compatibility)"


def assert_search_results_equivalent(
    legacy_results: list,
    hybridrag_results: list,
    exact_order: bool = False
):
    """
    Assert that search results are equivalent between modes.

    Args:
        legacy_results: Results from legacy mode (SQL search)
        hybridrag_results: Results from HybridRAG mode (vector + SQL search)
        exact_order: If True, results must be in exact same order
    """
    # Extract IDs
    legacy_ids = {item["id"] for item in legacy_results}
    hybridrag_ids = {item["id"] for item in hybridrag_results}

    # HybridRAG should return at least the same results as legacy (can be more)
    missing_results = legacy_ids - hybridrag_ids

    assert len(missing_results) == 0, \
        f"HybridRAG missing results that legacy found: {missing_results}"

    if exact_order:
        legacy_order = [item["id"] for item in legacy_results]
        hybridrag_order = [item["id"] for item in hybridrag_results]
        assert legacy_order == hybridrag_order[:len(legacy_order)], \
            "Search results in different order"


# ==============================================================================
# MODE SWITCHING FIXTURES
# ==============================================================================

@pytest.fixture
def force_legacy_mode():
    """Fixture to temporarily force legacy mode for a test"""
    original_value = os.getenv("HYBRIDRAG_ENABLED")
    os.environ["HYBRIDRAG_ENABLED"] = "false"
    yield
    if original_value is None:
        os.environ.pop("HYBRIDRAG_ENABLED", None)
    else:
        os.environ["HYBRIDRAG_ENABLED"] = original_value


@pytest.fixture
def force_hybridrag_mode():
    """Fixture to temporarily force HybridRAG mode for a test"""
    original_value = os.getenv("HYBRIDRAG_ENABLED")
    os.environ["HYBRIDRAG_ENABLED"] = "true"
    yield
    if original_value is None:
        os.environ.pop("HYBRIDRAG_ENABLED", None)
    else:
        os.environ["HYBRIDRAG_ENABLED"] = original_value


# ==============================================================================
# EXAMPLE COMPARISON TESTS
# ==============================================================================

def test_mode_detection():
    """Test that mode detection works correctly"""
    # By default, should be in legacy mode
    mode = get_current_mode()
    assert mode in ["legacy", "hybridrag"]

    # Mode should be consistent
    assert is_hybridrag_mode() == (mode == "hybridrag")


def test_basic_api_works_in_current_mode():
    """Test that basic API endpoints work regardless of mode"""
    # This test works in whichever mode is active
    response = client.get("/")
    assert response.status_code == 200

    response = client.get("/health")
    assert response.status_code == 200

    response = client.get("/conversations/")
    assert response.status_code == 200


def test_conversation_list_format_consistent():
    """
    Example test: Verify conversation list format is consistent across modes.

    Note: This test will be expanded in Phase 1 when dual-mode is implemented.
    Currently just demonstrates the pattern.
    """
    from backend.models import Conversation

    # Create test data
    db = TestingSessionLocal()
    try:
        conv1 = Conversation(title="Test 1", original_filename="test1.wav")
        conv2 = Conversation(title="Test 2", original_filename="test2.wav")
        db.add_all([conv1, conv2])
        db.commit()
    finally:
        db.close()

    # Get conversations via API
    response = client.get("/conversations/")
    assert response.status_code == 200

    conversations = response.json()
    assert len(conversations) == 2

    # Verify expected fields are present
    for conv in conversations:
        assert "id" in conv
        assert "title" in conv
        assert "original_filename" in conv
        assert "created_at" in conv


def test_comparison_helpers_work():
    """Test that comparison helper functions work correctly"""
    # Test conversation list comparison
    legacy = [
        {"id": 1, "title": "Test 1", "original_filename": "test1.wav"},
        {"id": 2, "title": "Test 2", "original_filename": "test2.wav"},
    ]

    hybridrag = [
        {"id": 1, "title": "Test 1", "original_filename": "test1.wav", "embedding_count": 10},
        {"id": 2, "title": "Test 2", "original_filename": "test2.wav", "embedding_count": 5},
    ]

    # Should pass - HybridRAG has additional fields but core fields match
    assert_conversation_lists_equivalent(legacy, hybridrag, allow_additional_fields=True)

    # Test schema compatibility
    legacy_response = {"id": 1, "title": "Test", "segments": []}
    hybridrag_response = {"id": 1, "title": "Test", "segments": [], "embeddings": []}

    assert_response_schemas_compatible(
        legacy_response,
        hybridrag_response,
        required_fields=["id", "title"]
    )

    # Test search results comparison
    legacy_search = [{"id": 1}, {"id": 2}]
    hybridrag_search = [{"id": 1}, {"id": 2}, {"id": 3}]  # HybridRAG found one more

    assert_search_results_equivalent(legacy_search, hybridrag_search, exact_order=False)


# ==============================================================================
# DUAL-MODE COMPARISON FRAMEWORK SUMMARY
# ==============================================================================
# Total framework tests: 4
#
# Mode Detection:       1 test (verify mode switching works)
# Basic Compatibility:  1 test (API works in both modes)
# Format Consistency:   1 test (response formats consistent)
# Helper Functions:     1 test (comparison utilities work)
#
# How to use this framework in later phases:
#
# 1. Run tests in legacy mode:
#    HYBRIDRAG_ENABLED=false pytest tests/
#
# 2. Run tests in HybridRAG mode:
#    HYBRIDRAG_ENABLED=true pytest tests/
#
# 3. Run dual-mode comparison tests:
#    pytest tests/test_dual_mode/ -v
#
# 4. Use comparison helpers in your tests:
#    from tests.test_dual_mode.test_comparison_framework import (
#        assert_conversation_lists_equivalent,
#        assert_search_results_equivalent
#    )
#
# This framework will be heavily used in Phase 5 (Search API) and Phase 6
# (Auto-Embedding) to verify feature parity.
# ==============================================================================
