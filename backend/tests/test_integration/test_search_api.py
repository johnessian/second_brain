"""
Test Search API (Phase 5)

Tests semantic search endpoints with HybridRAG feature flag gating.
Endpoints should only be available when HYBRIDRAG_ENABLED=true.

TDD Status: RED - Tests written first, should fail
"""

import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from unittest.mock import patch

from backend.main import app
from backend.database import SessionLocal
from backend import models
from backend.services import embedding_service


@pytest.fixture
def client():
    """Test client for API requests."""
    return TestClient(app)


@pytest.fixture
def db():
    """Database session for test setup."""
    database = SessionLocal()
    try:
        yield database
    finally:
        database.close()


@pytest.fixture
def sample_conversations_with_embeddings(db: Session):
    """
    Create sample conversations with embeddings for testing search.

    Creates two conversations with distinct semantic content:
    1. Machine learning conversation
    2. Cooking recipe conversation
    """
    # Create conversation 1: Machine learning topic
    conv1 = models.Conversation(
        title="Machine Learning Discussion",
        original_filename="ml_talk.mp3",
        file_path="/uploads/ml_talk.mp3"
    )
    db.add(conv1)
    db.flush()

    # Create speaker for conv1
    speaker1 = models.Speaker(
        conversation_id=conv1.id,
        original_name="SPEAKER_00",
        friendly_name="Alice"
    )
    db.add(speaker1)
    db.flush()

    # Create segments for conv1
    segment1 = models.TranscriptSegment(
        conversation_id=conv1.id,
        speaker_id=speaker1.id,
        text="Let's discuss neural networks and deep learning.",
        start_time="00:00:00",
        end_time="00:00:05"
    )
    db.add(segment1)
    db.flush()

    # Generate and save embeddings for conv1
    ml_text = "Machine learning and deep learning discussion"
    ml_embedding = embedding_service.embed_text(ml_text)
    if ml_embedding:
        conv1_embedding = models.ConversationEmbedding(
            conversation_id=conv1.id,
            embedding=ml_embedding,
            embedding_model="all-MiniLM-L6-v2"
        )
        db.add(conv1_embedding)

        segment1_embedding = models.SegmentEmbedding(
            segment_id=segment1.id,
            embedding=ml_embedding,
            embedding_model="all-MiniLM-L6-v2"
        )
        db.add(segment1_embedding)

    # Create conversation 2: Cooking topic
    conv2 = models.Conversation(
        title="Pasta Recipe",
        original_filename="cooking.mp3",
        file_path="/uploads/cooking.mp3"
    )
    db.add(conv2)
    db.flush()

    # Create speaker for conv2
    speaker2 = models.Speaker(
        conversation_id=conv2.id,
        original_name="SPEAKER_00",
        friendly_name="Bob"
    )
    db.add(speaker2)
    db.flush()

    # Create segments for conv2
    segment2 = models.TranscriptSegment(
        conversation_id=conv2.id,
        speaker_id=speaker2.id,
        text="First, boil the pasta in salted water.",
        start_time="00:00:00",
        end_time="00:00:03"
    )
    db.add(segment2)
    db.flush()

    # Generate and save embeddings for conv2
    cooking_text = "Cooking pasta recipe with ingredients"
    cooking_embedding = embedding_service.embed_text(cooking_text)
    if cooking_embedding:
        conv2_embedding = models.ConversationEmbedding(
            conversation_id=conv2.id,
            embedding=cooking_embedding,
            embedding_model="all-MiniLM-L6-v2"
        )
        db.add(conv2_embedding)

        segment2_embedding = models.SegmentEmbedding(
            segment_id=segment2.id,
            embedding=cooking_embedding,
            embedding_model="all-MiniLM-L6-v2"
        )
        db.add(segment2_embedding)

    db.commit()

    return {
        "ml_conversation": conv1,
        "cooking_conversation": conv2,
        "ml_segment": segment1,
        "cooking_segment": segment2
    }


# ============================================================================
# Feature Flag Gating Tests
# ============================================================================

def test_search_endpoint_unavailable_in_legacy_mode():
    """
    Test that /search endpoint returns 404 or appropriate error in legacy mode.

    When HYBRIDRAG_ENABLED=false, the search endpoint should not be available.
    This ensures backward compatibility and feature gating.
    """
    # Patch settings to simulate legacy mode (HYBRIDRAG_ENABLED=False)
    with patch('backend.routers.search.settings') as mock_settings:
        mock_settings.HYBRIDRAG_ENABLED = False

        client = TestClient(app)

        # Attempt to search
        response = client.get("/search?q=test")

        # Should return 404 (not found) or 403 (forbidden) in legacy mode
        assert response.status_code in [404, 403], \
            f"Search endpoint should not be available in legacy mode, got {response.status_code}"


def test_search_endpoint_available_in_hybridrag_mode(client, monkeypatch, sample_conversations_with_embeddings):
    """
    Test that /search endpoint is available in HybridRAG mode.

    When HYBRIDRAG_ENABLED=true, the search endpoint should respond successfully.
    """
    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Reload settings
    import importlib
    from backend import config
    importlib.reload(config)

    # Attempt to search
    response = client.get("/search?q=machine learning")

    # Should return 200 (success) in HybridRAG mode
    assert response.status_code == 200, \
        f"Search endpoint should be available in HybridRAG mode, got {response.status_code}"


# ============================================================================
# Search Functionality Tests
# ============================================================================

def test_search_conversations_returns_results(client, monkeypatch, sample_conversations_with_embeddings):
    """
    Test that searching for conversations returns relevant results.

    Should return conversations ranked by semantic similarity to query.
    """
    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Reload settings
    import importlib
    from backend import config
    importlib.reload(config)

    # Search for machine learning
    response = client.get("/search?q=neural networks&type=conversations")

    assert response.status_code == 200
    data = response.json()

    # Should return results
    assert "results" in data
    assert len(data["results"]) > 0

    # Results should have required fields
    first_result = data["results"][0]
    assert "conversation_id" in first_result
    assert "similarity" in first_result
    assert "title" in first_result

    # Most similar should be ML conversation
    assert first_result["title"] == "Machine Learning Discussion"


def test_search_segments_returns_results(client, monkeypatch, sample_conversations_with_embeddings):
    """
    Test that searching for segments returns relevant results.

    Should return transcript segments ranked by semantic similarity to query.
    """
    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Reload settings
    import importlib
    from backend import config
    importlib.reload(config)

    # Search for cooking
    response = client.get("/search?q=cooking pasta&type=segments")

    assert response.status_code == 200
    data = response.json()

    # Should return results
    assert "results" in data
    assert len(data["results"]) > 0

    # Results should have required fields
    first_result = data["results"][0]
    assert "segment_id" in first_result
    assert "similarity" in first_result
    assert "text" in first_result

    # Most similar should be cooking segment
    assert "pasta" in first_result["text"].lower()


def test_search_defaults_to_conversations(client, monkeypatch, sample_conversations_with_embeddings):
    """
    Test that search defaults to conversation search when type not specified.
    """
    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Reload settings
    import importlib
    from backend import config
    importlib.reload(config)

    # Search without type parameter
    response = client.get("/search?q=machine learning")

    assert response.status_code == 200
    data = response.json()

    # Should return conversation results (has conversation_id)
    assert len(data["results"]) > 0
    assert "conversation_id" in data["results"][0]


# ============================================================================
# Query Parameter Tests
# ============================================================================

def test_search_empty_query_returns_error(client, monkeypatch):
    """
    Test that searching with empty query returns error.

    Empty queries should be rejected with 400 Bad Request.
    """
    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Reload settings
    import importlib
    from backend import config
    importlib.reload(config)

    # Search with empty query
    response = client.get("/search?q=")

    # Should return 400 (bad request)
    assert response.status_code == 400, \
        f"Empty query should return 400, got {response.status_code}"


def test_search_respects_limit_parameter(client, monkeypatch, sample_conversations_with_embeddings):
    """
    Test that limit parameter controls number of results returned.
    """
    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Reload settings
    import importlib
    from backend import config
    importlib.reload(config)

    # Search with limit=1
    response = client.get("/search?q=conversation&limit=1")

    assert response.status_code == 200
    data = response.json()

    # Should return at most 1 result
    assert len(data["results"]) <= 1


def test_search_respects_threshold_parameter(client, monkeypatch, sample_conversations_with_embeddings):
    """
    Test that threshold parameter filters results by minimum similarity.
    """
    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Reload settings
    import importlib
    from backend import config
    importlib.reload(config)

    # Search with very high threshold (0.99) - should return few/no results
    response = client.get("/search?q=test&threshold=0.99")

    assert response.status_code == 200
    data = response.json()

    # All results should have similarity >= threshold
    for result in data["results"]:
        assert result["similarity"] >= 0.99, \
            f"Result similarity {result['similarity']} should be >= 0.99"


def test_search_default_limit_is_10(client, monkeypatch, sample_conversations_with_embeddings):
    """
    Test that default limit is 10 when not specified.
    """
    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Reload settings
    import importlib
    from backend import config
    importlib.reload(config)

    # Search without limit parameter
    response = client.get("/search?q=conversation")

    assert response.status_code == 200
    data = response.json()

    # Should return at most 10 results
    assert len(data["results"]) <= 10


# ============================================================================
# Security Tests
# ============================================================================

def test_search_sanitizes_pii_in_queries(client, monkeypatch, sample_conversations_with_embeddings):
    """
    Test that PII is sanitized from search queries before embedding.

    Queries containing email, phone, credit card, or SSN should be sanitized
    to prevent sensitive data leakage through embeddings.
    """
    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Reload settings
    import importlib
    from backend import config
    importlib.reload(config)

    # Search with PII in query
    query_with_pii = "Contact john.doe@example.com about machine learning"
    response = client.get(f"/search?q={query_with_pii}")

    assert response.status_code == 200
    # PII should be sanitized internally (we can't directly test this,
    # but the endpoint should not crash and should return results)
    data = response.json()
    assert "results" in data


def test_search_invalid_type_returns_error(client, monkeypatch):
    """
    Test that invalid search type returns error.

    Only 'conversations' and 'segments' are valid types.
    """
    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Reload settings
    import importlib
    from backend import config
    importlib.reload(config)

    # Search with invalid type
    response = client.get("/search?q=test&type=invalid")

    # Should return 400 or 422 (validation error)
    assert response.status_code in [400, 422], \
        f"Invalid type should return error, got {response.status_code}"


# ============================================================================
# Edge Case Tests
# ============================================================================

def test_search_no_embeddings_returns_empty(client, monkeypatch, db):
    """
    Test that search returns empty results when no embeddings exist.
    """
    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Reload settings
    import importlib
    from backend import config
    importlib.reload(config)

    # Clear all embeddings
    db.query(models.ConversationEmbedding).delete()
    db.query(models.SegmentEmbedding).delete()
    db.commit()

    # Search should return empty results
    response = client.get("/search?q=anything")

    assert response.status_code == 200
    data = response.json()
    assert data["results"] == []


def test_search_very_long_query_works(client, monkeypatch, sample_conversations_with_embeddings):
    """
    Test that very long queries are handled gracefully.

    Long queries should be truncated by the embedding model if needed.
    """
    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Reload settings
    import importlib
    from backend import config
    importlib.reload(config)

    # Create a very long query (1000 words)
    long_query = " ".join(["machine learning"] * 1000)
    response = client.get(f"/search?q={long_query}")

    assert response.status_code == 200
    # Should not crash and should return results
    data = response.json()
    assert "results" in data
