"""
Test Embedding Service (Phase 3)

Tests for generating, sanitizing, and storing vector embeddings.
Following TDD RED-GREEN-REFACTOR methodology.

TDD Status: RED - Tests written first, should fail
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from backend.services import embedding_service
from backend import models
from backend.database import SessionLocal


# =============================================================================
# Text Embedding Tests
# =============================================================================

def test_embed_text_returns_vector():
    """
    Test that embed_text() returns a vector embedding.

    Should return a list/array of floats representing the text embedding.
    """
    text = "This is a test conversation about machine learning"

    embedding = embedding_service.embed_text(text)

    assert embedding is not None, "Embedding should not be None"
    assert isinstance(embedding, (list, tuple)), "Embedding should be a list or tuple"
    assert len(embedding) > 0, "Embedding should not be empty"
    assert all(isinstance(x, (int, float)) for x in embedding), \
        "All embedding values should be numeric"


def test_embed_text_correct_dimensions():
    """
    Test that embeddings have correct dimensions (384 for all-MiniLM-L6-v2).

    Model: sentence-transformers/all-MiniLM-L6-v2
    Expected dimensions: 384
    """
    text = "Test text for dimension validation"

    embedding = embedding_service.embed_text(text)

    assert len(embedding) == 384, \
        "Embedding should have 384 dimensions (all-MiniLM-L6-v2)"


def test_embed_text_deterministic():
    """
    Test that same text produces same embedding (deterministic).

    This is critical for caching and consistency - the same text
    should always produce the same embedding.
    """
    text = "Deterministic test text"

    embedding1 = embedding_service.embed_text(text)
    embedding2 = embedding_service.embed_text(text)

    assert embedding1 == embedding2, \
        "Same text should produce identical embeddings"


def test_embed_empty_text_returns_none():
    """
    Test that embedding empty text returns None or raises error.

    Empty text cannot be meaningfully embedded.
    """
    result = embedding_service.embed_text("")

    assert result is None or result == [], \
        "Empty text should return None or empty list"


# =============================================================================
# Text Sanitization Tests
# =============================================================================

def test_sanitize_text_removes_pii():
    """
    Test that sanitize_text() removes PII before embedding.

    CRITICAL SECURITY: PII must be removed before creating embeddings
    to prevent leakage through semantic search.

    Examples of PII to remove:
    - Email addresses
    - Phone numbers
    - Credit card numbers
    - SSNs
    """
    text_with_pii = """
    Contact me at john.doe@example.com or call 555-123-4567.
    My credit card is 4532-1234-5678-9010.
    SSN: 123-45-6789
    """

    sanitized = embedding_service.sanitize_text(text_with_pii)

    # PII should be removed or masked
    assert "@" not in sanitized or "[EMAIL]" in sanitized, \
        "Email should be removed or masked"
    assert "555-123-4567" not in sanitized, \
        "Phone number should be removed"
    assert "4532-1234-5678-9010" not in sanitized, \
        "Credit card should be removed"
    assert "123-45-6789" not in sanitized, \
        "SSN should be removed"


def test_sanitize_text_preserves_content():
    """
    Test that sanitization preserves non-PII content.

    Sanitization should remove PII but keep the conversation context
    intact so embeddings remain meaningful.
    """
    text = "This is a conversation about machine learning and AI."

    sanitized = embedding_service.sanitize_text(text)

    assert "machine learning" in sanitized.lower(), \
        "Non-PII content should be preserved"
    assert "ai" in sanitized.lower() or "artificial intelligence" in sanitized.lower(), \
        "Context should be preserved"


def test_sanitize_text_handles_unicode():
    """
    Test that sanitization handles unicode characters properly.

    Many conversations contain unicode (émojis, accents, etc.)
    """
    text = "Conversation about café ☕ and résumé 📄"

    sanitized = embedding_service.sanitize_text(text)

    assert sanitized is not None, "Sanitized text should not be None"
    assert len(sanitized) > 0, "Sanitized text should not be empty"


# =============================================================================
# PII Detection Tests
# =============================================================================

def test_detect_pii_finds_email():
    """
    Test that PII detection identifies email addresses.
    """
    text = "Contact: user@example.com"

    has_pii = embedding_service.detect_pii(text)

    assert has_pii is True, "Should detect email as PII"


def test_detect_pii_finds_phone():
    """
    Test that PII detection identifies phone numbers.
    """
    text = "Call me at 555-123-4567"

    has_pii = embedding_service.detect_pii(text)

    assert has_pii is True, "Should detect phone number as PII"


def test_detect_pii_clean_text():
    """
    Test that PII detection returns False for clean text.
    """
    text = "This is a conversation about technology and innovation."

    has_pii = embedding_service.detect_pii(text)

    assert has_pii is False, "Clean text should not be flagged as containing PII"


# =============================================================================
# Database Integration Tests
# =============================================================================

def test_save_conversation_embedding():
    """
    Test saving conversation embedding to database.

    Should create ConversationEmbedding record with:
    - conversation_id foreign key
    - embedding vector (JSON)
    - embedding_model name
    - created_at timestamp
    """
    db = SessionLocal()
    try:
        # Create test conversation
        conv = models.Conversation(
            title="Test Embedding Conversation",
            original_filename="test.mp3"
        )
        db.add(conv)
        db.commit()
        db.refresh(conv)

        # Create test embedding
        test_embedding = [0.1] * 384  # 384-dimensional vector

        # Save embedding
        saved = embedding_service.save_conversation_embedding(
            db=db,
            conversation_id=conv.id,
            embedding=test_embedding,
            model_name="all-MiniLM-L6-v2"
        )

        assert saved is not None, "Should return saved embedding"
        assert saved.conversation_id == conv.id, "Should link to conversation"
        assert saved.embedding == test_embedding, "Should store embedding vector"
        assert saved.embedding_model == "all-MiniLM-L6-v2", "Should store model name"
        assert saved.created_at is not None, "Should have timestamp"

    finally:
        db.close()


def test_save_segment_embedding():
    """
    Test saving segment embedding to database.
    """
    db = SessionLocal()
    try:
        # Create test conversation and segment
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

        segment = models.TranscriptSegment(
            text="Test segment text",
            start_time="0.0",
            end_time="5.0",
            speaker_id=speaker.id,
            conversation_id=conv.id
        )
        db.add(segment)
        db.commit()
        db.refresh(segment)

        # Create test embedding
        test_embedding = [0.2] * 384

        # Save embedding
        saved = embedding_service.save_segment_embedding(
            db=db,
            segment_id=segment.id,
            embedding=test_embedding,
            model_name="all-MiniLM-L6-v2"
        )

        assert saved is not None, "Should return saved embedding"
        assert saved.segment_id == segment.id, "Should link to segment"
        assert saved.embedding == test_embedding, "Should store embedding"

    finally:
        db.close()


def test_retrieve_conversation_embedding():
    """
    Test retrieving conversation embedding from database.
    """
    db = SessionLocal()
    try:
        # Create and save test data
        conv = models.Conversation(title="Test", original_filename="test.mp3")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        test_embedding = [0.3] * 384

        saved = embedding_service.save_conversation_embedding(
            db=db,
            conversation_id=conv.id,
            embedding=test_embedding,
            model_name="all-MiniLM-L6-v2"
        )

        # Retrieve embedding
        retrieved = embedding_service.get_conversation_embedding(
            db=db,
            conversation_id=conv.id
        )

        assert retrieved is not None, "Should retrieve embedding"
        assert retrieved.id == saved.id, "Should retrieve same embedding"
        assert retrieved.embedding == test_embedding, "Embedding should match"

    finally:
        db.close()


# =============================================================================
# Batch Processing Tests
# =============================================================================

def test_embed_batch_multiple_texts():
    """
    Test batch embedding of multiple texts for efficiency.

    Batch processing is more efficient than individual embeddings
    when processing multiple texts.
    """
    texts = [
        "First conversation text",
        "Second conversation text",
        "Third conversation text"
    ]

    embeddings = embedding_service.embed_batch(texts)

    assert len(embeddings) == 3, "Should return embedding for each text"
    assert all(len(e) == 384 for e in embeddings), \
        "All embeddings should have correct dimensions"


def test_embed_batch_empty_list():
    """
    Test batch embedding with empty list returns empty result.
    """
    embeddings = embedding_service.embed_batch([])

    assert embeddings == [], "Empty input should return empty output"


def test_embed_batch_performance():
    """
    Test that batch embedding is faster than individual embeddings.

    This is not a strict performance test but validates that
    batch processing exists and works.
    """
    texts = ["Text " + str(i) for i in range(5)]

    # Batch should work (actual performance comparison not in unit test)
    embeddings = embedding_service.embed_batch(texts)

    assert len(embeddings) == 5, "Batch processing should work"


# =============================================================================
# Model Loading Tests
# =============================================================================

def test_get_embedding_model_loads_model():
    """
    Test that embedding model is loaded and cached.

    Model should be loaded once and reused for efficiency.
    """
    model = embedding_service.get_embedding_model()

    assert model is not None, "Model should be loaded"


def test_get_embedding_model_caches_instance():
    """
    Test that model is cached (same instance returned).

    Loading models is expensive - should only load once.
    """
    model1 = embedding_service.get_embedding_model()
    model2 = embedding_service.get_embedding_model()

    assert model1 is model2, "Should return cached model instance"


# =============================================================================
# Error Handling Tests
# =============================================================================

def test_embed_text_handles_very_long_text():
    """
    Test that very long text is handled appropriately.

    Models have token limits - text should be truncated or chunked.
    """
    # Create very long text (> 512 tokens)
    long_text = "word " * 1000

    embedding = embedding_service.embed_text(long_text)

    assert embedding is not None, "Should handle long text"
    assert len(embedding) == 384, "Should still return correct dimensions"


def test_save_embedding_duplicate_handling():
    """
    Test that saving duplicate embeddings is handled appropriately.

    A conversation might be re-embedded with same model - should either
    update or create new versioned embedding.
    """
    db = SessionLocal()
    try:
        conv = models.Conversation(title="Test", original_filename="test.mp3")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        embedding1 = [0.4] * 384
        embedding2 = [0.5] * 384

        # Save first embedding
        saved1 = embedding_service.save_conversation_embedding(
            db=db,
            conversation_id=conv.id,
            embedding=embedding1,
            model_name="all-MiniLM-L6-v2"
        )

        # Save second embedding (same conversation, same model)
        saved2 = embedding_service.save_conversation_embedding(
            db=db,
            conversation_id=conv.id,
            embedding=embedding2,
            model_name="all-MiniLM-L6-v2"
        )

        # Should handle gracefully (either update or create new version)
        assert saved2 is not None, "Should handle duplicate save"

    finally:
        db.close()
