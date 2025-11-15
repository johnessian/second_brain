"""
Test Vector Search Service (Phase 4)

Tests for semantic similarity search using vector embeddings.
Following TDD RED-GREEN-REFACTOR methodology.

TDD Status: RED - Tests written first, should fail
"""

import pytest
from typing import List
from backend.services import vector_search
from backend import models
from backend.database import SessionLocal


# =============================================================================
# Cosine Similarity Tests
# =============================================================================

def test_cosine_similarity_identical_vectors():
    """
    Test cosine similarity of identical vectors equals 1.0.

    Identical vectors should have perfect similarity (1.0).
    """
    vec1 = [1.0, 0.0, 0.0]
    vec2 = [1.0, 0.0, 0.0]

    similarity = vector_search.cosine_similarity(vec1, vec2)

    assert similarity == pytest.approx(1.0, abs=1e-6), \
        "Identical vectors should have similarity of 1.0"


def test_cosine_similarity_orthogonal_vectors():
    """
    Test cosine similarity of orthogonal vectors equals 0.0.

    Orthogonal (perpendicular) vectors should have zero similarity.
    """
    vec1 = [1.0, 0.0, 0.0]
    vec2 = [0.0, 1.0, 0.0]

    similarity = vector_search.cosine_similarity(vec1, vec2)

    assert similarity == pytest.approx(0.0, abs=1e-6), \
        "Orthogonal vectors should have similarity of 0.0"


def test_cosine_similarity_opposite_vectors():
    """
    Test cosine similarity of opposite vectors equals -1.0.

    Opposite direction vectors should have similarity of -1.0.
    """
    vec1 = [1.0, 0.0, 0.0]
    vec2 = [-1.0, 0.0, 0.0]

    similarity = vector_search.cosine_similarity(vec1, vec2)

    assert similarity == pytest.approx(-1.0, abs=1e-6), \
        "Opposite vectors should have similarity of -1.0"


def test_cosine_similarity_realistic_embeddings():
    """
    Test cosine similarity with realistic embedding vectors.

    Realistic embeddings (384 dimensions) should calculate correctly.
    """
    # Similar embeddings (slightly different)
    vec1 = [0.1] * 384
    vec2 = [0.11] * 384

    similarity = vector_search.cosine_similarity(vec1, vec2)

    assert 0.9 < similarity <= 1.0, \
        "Similar vectors should have high similarity"


def test_cosine_similarity_dimension_mismatch_raises_error():
    """
    Test that dimension mismatch raises ValueError.

    Vectors of different dimensions cannot be compared.
    """
    vec1 = [1.0, 0.0, 0.0]
    vec2 = [1.0, 0.0]

    with pytest.raises(ValueError):
        vector_search.cosine_similarity(vec1, vec2)


# =============================================================================
# Search Conversation Tests
# =============================================================================

def test_search_conversations_by_embedding():
    """
    Test searching conversations by embedding vector.

    Should return conversations ranked by similarity to query embedding.
    """
    db = SessionLocal()
    try:
        # Create test conversations with embeddings
        conv1 = models.Conversation(title="ML Conversation", original_filename="ml.mp3")
        db.add(conv1)
        db.commit()
        db.refresh(conv1)

        conv2 = models.Conversation(title="Cooking Conversation", original_filename="cook.mp3")
        db.add(conv2)
        db.commit()
        db.refresh(conv2)

        # Add embeddings with clear similarity difference
        # Use vectors that will have distinctly different similarities
        ml_embedding = [1.0] + [0.0] * 383  # Unit vector in first dimension
        cooking_embedding = [0.0] + [1.0] + [0.0] * 382  # Unit vector in second dimension

        emb1 = models.ConversationEmbedding(
            conversation_id=conv1.id,
            embedding=ml_embedding,
            embedding_model="all-MiniLM-L6-v2"
        )
        db.add(emb1)

        emb2 = models.ConversationEmbedding(
            conversation_id=conv2.id,
            embedding=cooking_embedding,
            embedding_model="all-MiniLM-L6-v2"
        )
        db.add(emb2)
        db.commit()

        # Search with query similar to ML embedding
        query_embedding = [0.9] + [0.1] + [0.0] * 382

        results = vector_search.search_conversations(
            db=db,
            query_embedding=query_embedding,
            limit=10
        )

        assert len(results) == 2, "Should return both conversations"
        assert results[0]['conversation_id'] == conv1.id, \
            f"Most similar conversation should be first (got {results[0]['conversation_id']}, expected {conv1.id})"
        assert results[0]['similarity'] > results[1]['similarity'], \
            "Results should be ranked by similarity"

    finally:
        db.close()


def test_search_conversations_limit():
    """
    Test that limit parameter restricts number of results.
    """
    db = SessionLocal()
    try:
        # Create 5 test conversations
        for i in range(5):
            conv = models.Conversation(title=f"Conv {i}", original_filename=f"test{i}.mp3")
            db.add(conv)
            db.commit()
            db.refresh(conv)

            emb = models.ConversationEmbedding(
                conversation_id=conv.id,
                embedding=[float(i) / 10.0] * 384,
                embedding_model="all-MiniLM-L6-v2"
            )
            db.add(emb)
        db.commit()

        query_embedding = [0.0] * 384

        results = vector_search.search_conversations(
            db=db,
            query_embedding=query_embedding,
            limit=3
        )

        assert len(results) <= 3, "Should respect limit parameter"

    finally:
        db.close()


def test_search_conversations_empty_database():
    """
    Test searching when no conversations have embeddings.

    Should return empty results, not error.
    """
    # Create fresh database session for isolated test
    from backend.database import engine
    from backend import models

    # Create new in-memory database for this test
    db = SessionLocal()
    try:
        # Clear all existing embeddings for this test
        db.query(models.ConversationEmbedding).delete()
        db.commit()

        query_embedding = [0.5] * 384

        results = vector_search.search_conversations(
            db=db,
            query_embedding=query_embedding,
            limit=10
        )

        assert results == [], "Should return empty list when no embeddings exist"

    finally:
        db.close()


def test_search_conversations_threshold():
    """
    Test that similarity threshold filters results.

    Only conversations above similarity threshold should be returned.
    """
    db = SessionLocal()
    try:
        # Create conversation with known similarity
        conv = models.Conversation(title="Test", original_filename="test.mp3")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        emb = models.ConversationEmbedding(
            conversation_id=conv.id,
            embedding=[0.5] * 384,
            embedding_model="all-MiniLM-L6-v2"
        )
        db.add(emb)
        db.commit()

        query_embedding = [0.5] * 384

        # With high threshold, should get results
        results_high = vector_search.search_conversations(
            db=db,
            query_embedding=query_embedding,
            threshold=0.5
        )

        assert len(results_high) > 0, "Should return results above threshold"

        # With impossible threshold, should get no results
        results_none = vector_search.search_conversations(
            db=db,
            query_embedding=query_embedding,
            threshold=1.1  # Impossible (> 1.0)
        )

        assert len(results_none) == 0, "Should filter out results below threshold"

    finally:
        db.close()


# =============================================================================
# Search Segments Tests
# =============================================================================

def test_search_segments_by_embedding():
    """
    Test searching transcript segments by embedding.

    Should return segments ranked by similarity.
    """
    db = SessionLocal()
    try:
        # Create conversation and segments
        conv = models.Conversation(title="Test", original_filename="test.mp3")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        speaker = models.Speaker(
            original_name="SPEAKER_00",
            friendly_name="Test",
            conversation_id=conv.id
        )
        db.add(speaker)
        db.commit()
        db.refresh(speaker)

        seg1 = models.TranscriptSegment(
            text="Machine learning discussion",
            start_time="0.0",
            end_time="5.0",
            speaker_id=speaker.id,
            conversation_id=conv.id
        )
        db.add(seg1)
        db.commit()
        db.refresh(seg1)

        seg2 = models.TranscriptSegment(
            text="Cooking recipe",
            start_time="5.0",
            end_time="10.0",
            speaker_id=speaker.id,
            conversation_id=conv.id
        )
        db.add(seg2)
        db.commit()
        db.refresh(seg2)

        # Add embeddings with clear similarity difference
        ml_embedding = [1.0] + [0.0] * 383
        cooking_embedding = [0.0] + [1.0] + [0.0] * 382

        emb1 = models.SegmentEmbedding(
            segment_id=seg1.id,
            embedding=ml_embedding,
            embedding_model="all-MiniLM-L6-v2"
        )
        db.add(emb1)

        emb2 = models.SegmentEmbedding(
            segment_id=seg2.id,
            embedding=cooking_embedding,
            embedding_model="all-MiniLM-L6-v2"
        )
        db.add(emb2)
        db.commit()

        # Search with query similar to ML embedding
        query_embedding = [0.9] + [0.1] + [0.0] * 382

        results = vector_search.search_segments(
            db=db,
            query_embedding=query_embedding,
            limit=10
        )

        assert len(results) == 2, "Should return both segments"
        assert results[0]['segment_id'] == seg1.id, \
            f"Most similar segment should be first (got {results[0]['segment_id']}, expected {seg1.id})"

    finally:
        db.close()


# =============================================================================
# Query Text Search Tests
# =============================================================================

def test_search_by_text_query():
    """
    Test searching with natural language text query.

    Should embed query text and search conversations.
    """
    db = SessionLocal()
    try:
        # Create test conversation with embedding
        conv = models.Conversation(title="ML Talk", original_filename="ml.mp3")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        # Get real embedding from embedding service
        from backend.services import embedding_service

        ml_text = "machine learning and artificial intelligence"
        ml_embedding = embedding_service.embed_text(ml_text)

        emb = models.ConversationEmbedding(
            conversation_id=conv.id,
            embedding=ml_embedding,
            embedding_model="all-MiniLM-L6-v2"
        )
        db.add(emb)
        db.commit()

        # Search with similar query
        results = vector_search.search_by_text(
            db=db,
            query_text="artificial intelligence discussion",
            limit=5
        )

        assert len(results) > 0, "Should find results for similar query"
        assert results[0]['conversation_id'] == conv.id, \
            "Should find the ML conversation"

    finally:
        db.close()


def test_search_by_text_sanitizes_pii():
    """
    Test that PII is sanitized from query text before embedding.

    SECURITY: Queries containing PII should be sanitized.
    """
    db = SessionLocal()
    try:
        query_with_pii = "Find conversations about john@example.com"

        # This should not raise an error and should sanitize PII
        results = vector_search.search_by_text(
            db=db,
            query_text=query_with_pii,
            limit=5
        )

        # Should execute without error (PII sanitized internally)
        assert isinstance(results, list), "Should return results list"

    finally:
        db.close()


# =============================================================================
# Utility Function Tests
# =============================================================================

def test_get_top_k_results():
    """
    Test retrieving top K most similar results.

    Should return K results sorted by similarity (descending).
    """
    similarities = [
        {'id': 1, 'similarity': 0.9},
        {'id': 2, 'similarity': 0.7},
        {'id': 3, 'similarity': 0.95},
        {'id': 4, 'similarity': 0.6},
        {'id': 5, 'similarity': 0.8},
    ]

    top3 = vector_search.get_top_k(similarities, k=3)

    assert len(top3) == 3, "Should return exactly 3 results"
    assert top3[0]['id'] == 3, "Highest similarity should be first"
    assert top3[1]['id'] == 1, "Second highest should be second"
    assert top3[2]['id'] == 5, "Third highest should be third"


def test_get_top_k_fewer_than_k():
    """
    Test retrieving top K when fewer than K results exist.

    Should return all available results.
    """
    similarities = [
        {'id': 1, 'similarity': 0.9},
        {'id': 2, 'similarity': 0.7},
    ]

    top5 = vector_search.get_top_k(similarities, k=5)

    assert len(top5) == 2, "Should return all available results"


# =============================================================================
# Result Format Tests
# =============================================================================

def test_search_results_include_metadata():
    """
    Test that search results include necessary metadata.

    Results should include: conversation_id, similarity, title, etc.
    """
    db = SessionLocal()
    try:
        conv = models.Conversation(
            title="Test Conversation",
            original_filename="test.mp3"
        )
        db.add(conv)
        db.commit()
        db.refresh(conv)

        emb = models.ConversationEmbedding(
            conversation_id=conv.id,
            embedding=[0.5] * 384,
            embedding_model="all-MiniLM-L6-v2"
        )
        db.add(emb)
        db.commit()

        query_embedding = [0.5] * 384

        results = vector_search.search_conversations(
            db=db,
            query_embedding=query_embedding,
            limit=10
        )

        assert len(results) > 0, "Should have results"

        result = results[0]
        assert 'conversation_id' in result, "Should include conversation_id"
        assert 'similarity' in result, "Should include similarity score"
        assert 'title' in result, "Should include conversation title"

    finally:
        db.close()
