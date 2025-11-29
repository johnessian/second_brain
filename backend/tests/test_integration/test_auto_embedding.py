"""
Test Auto-Embedding (Phase 6)

Tests automatic embedding generation for new conversations and segments.
Auto-embedding should only happen when HYBRIDRAG_ENABLED=true.

TDD Status: RED - Tests written first, should fail
"""

import os
import pytest
from sqlalchemy.orm import Session
from unittest.mock import patch, MagicMock

from backend.database import SessionLocal
from backend import models
from backend.services.conversation_service import ConversationService
from backend.services import embedding_service


@pytest.fixture
def db():
    """Database session for test setup."""
    database = SessionLocal()
    try:
        yield database
    finally:
        database.close()


@pytest.fixture
def conversation_service(db: Session):
    """Conversation service instance for testing."""
    return ConversationService(db)


@pytest.fixture
def sample_transcription_result():
    """Sample transcription result for testing."""
    return {
        "segments": [
            {
                "text": "Hello, this is a test conversation about machine learning.",
                "start": 0.0,
                "end": 3.5,
                "speaker": "SPEAKER_00"
            },
            {
                "text": "Machine learning is fascinating.",
                "start": 3.5,
                "end": 6.0,
                "speaker": "SPEAKER_01"
            },
            {
                "text": "Let's discuss neural networks.",
                "start": 6.0,
                "end": 8.5,
                "speaker": "SPEAKER_00"
            }
        ],
        "language": "en"
    }


# ============================================================================
# Auto-Embedding Tests (HybridRAG Mode Only)
# ============================================================================

def test_embeddings_generated_after_transcription_in_hybridrag_mode(
    db, conversation_service, sample_transcription_result, monkeypatch
):
    """
    Test that embeddings are automatically generated after transcription in HybridRAG mode.

    When HYBRIDRAG_ENABLED=true, after successful transcription:
    - Conversation embedding should be created
    - Segment embeddings should be created for all segments
    """
    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Create conversation
    conversation = models.Conversation(
        title="Test Conversation",
        original_filename="test.mp3",
        file_path="/uploads/test.mp3"
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    # Mock transcription to return sample result
    with patch('backend.transcription.transcribe_audio', return_value=sample_transcription_result):
        with patch('backend.transcription._whisper_model', MagicMock()):
            # Process transcription
            success = conversation_service.process_transcription(conversation)
            assert success, "Transcription should succeed"

    # Verify conversation embedding was created
    conv_embedding = db.query(models.ConversationEmbedding).filter(
        models.ConversationEmbedding.conversation_id == conversation.id
    ).first()

    assert conv_embedding is not None, "Conversation embedding should be created in HybridRAG mode"
    assert conv_embedding.embedding is not None, "Embedding vector should exist"
    assert len(conv_embedding.embedding) == 384, "Embedding should be 384-dimensional"
    assert conv_embedding.embedding_model == "all-MiniLM-L6-v2", "Should use correct model"

    # Verify segment embeddings were created
    segments = db.query(models.TranscriptSegment).filter(
        models.TranscriptSegment.conversation_id == conversation.id
    ).all()

    assert len(segments) == 3, "Should have 3 segments"

    for segment in segments:
        seg_embedding = db.query(models.SegmentEmbedding).filter(
            models.SegmentEmbedding.segment_id == segment.id
        ).first()

        assert seg_embedding is not None, f"Segment {segment.id} should have embedding"
        assert seg_embedding.embedding is not None, "Segment embedding vector should exist"
        assert len(seg_embedding.embedding) == 384, "Segment embedding should be 384-dimensional"


def test_no_embeddings_generated_in_legacy_mode(
    db, sample_transcription_result
):
    """
    Test that embeddings are NOT generated in legacy mode.

    When HYBRIDRAG_ENABLED=false (default), embeddings should not be created
    automatically to maintain backward compatibility.
    """
    # Create conversation
    conversation = models.Conversation(
        title="Test Conversation",
        original_filename="test.mp3",
        file_path="/uploads/test.mp3"
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    # Patch settings to simulate legacy mode (HYBRIDRAG_ENABLED=False)
    with patch('backend.services.conversation_service.settings') as mock_settings:
        mock_settings.HYBRIDRAG_ENABLED = False
        # Create a fresh service with mocked settings
        conversation_service = ConversationService(db)

        # Mock transcription
        with patch('backend.transcription.transcribe_audio', return_value=sample_transcription_result):
            with patch('backend.transcription._whisper_model', MagicMock()):
                success = conversation_service.process_transcription(conversation)
                assert success, "Transcription should succeed"

    # Verify NO conversation embedding was created
    conv_embedding = db.query(models.ConversationEmbedding).filter(
        models.ConversationEmbedding.conversation_id == conversation.id
    ).first()

    assert conv_embedding is None, "No conversation embedding should be created in legacy mode"

    # Verify NO segment embeddings were created
    segments = db.query(models.TranscriptSegment).filter(
        models.TranscriptSegment.conversation_id == conversation.id
    ).all()

    for segment in segments:
        seg_embedding = db.query(models.SegmentEmbedding).filter(
            models.SegmentEmbedding.segment_id == segment.id
        ).first()

        assert seg_embedding is None, f"Segment {segment.id} should not have embedding in legacy mode"


# ============================================================================
# Embedding Status Tests
# ============================================================================

def test_has_embedding_method_returns_true_when_embedding_exists(db):
    """
    Test that has_embedding() method returns True when embedding exists.
    """
    # Create conversation with embedding
    conversation = models.Conversation(
        title="Test",
        original_filename="test.mp3",
        file_path="/uploads/test.mp3"
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    # Create embedding
    embedding = embedding_service.embed_text("test text")
    conv_embedding = models.ConversationEmbedding(
        conversation_id=conversation.id,
        embedding=embedding,
        embedding_model="all-MiniLM-L6-v2"
    )
    db.add(conv_embedding)
    db.commit()

    # Test has_embedding
    assert conversation.has_embedding() is True, "Should return True when embedding exists"


def test_has_embedding_method_returns_false_when_no_embedding(db):
    """
    Test that has_embedding() method returns False when no embedding exists.
    """
    # Create conversation without embedding
    conversation = models.Conversation(
        title="Test",
        original_filename="test.mp3",
        file_path="/uploads/test.mp3"
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    # Test has_embedding
    assert conversation.has_embedding() is False, "Should return False when no embedding exists"


# ============================================================================
# Re-Embedding Endpoint Tests
# ============================================================================

def test_re_embedding_endpoint_exists_in_hybridrag_mode(monkeypatch):
    """
    Test that re-embedding endpoint is available in HybridRAG mode.
    """
    from fastapi.testclient import TestClient
    from backend.main import app

    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    client = TestClient(app)

    # Create test conversation with segment
    db = SessionLocal()
    conversation = models.Conversation(
        title="Test",
        original_filename="test.mp3",
        file_path="/uploads/test.mp3"
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    # Add speaker and segment
    speaker = models.Speaker(
        conversation_id=conversation.id,
        original_name="SPEAKER_00"
    )
    db.add(speaker)
    db.commit()
    db.refresh(speaker)

    segment = models.TranscriptSegment(
        conversation_id=conversation.id,
        speaker_id=speaker.id,
        text="Test text",
        start_time="0.0",
        end_time="1.0"
    )
    db.add(segment)
    db.commit()

    conv_id = conversation.id
    db.close()

    # Attempt to re-embed
    response = client.post(f"/conversations/{conv_id}/embed")

    # Should return 200 (success) or 201 (created) in HybridRAG mode
    assert response.status_code in [200, 201], \
        f"Re-embedding endpoint should be available in HybridRAG mode, got {response.status_code}"


def test_re_embedding_endpoint_unavailable_in_legacy_mode():
    """
    Test that re-embedding endpoint returns 404 in legacy mode.
    """
    from fastapi.testclient import TestClient
    from backend.main import app

    # Patch settings to simulate legacy mode (HYBRIDRAG_ENABLED=False)
    with patch('backend.routers.conversations.settings') as mock_settings:
        mock_settings.HYBRIDRAG_ENABLED = False

        client = TestClient(app)

        # Attempt to re-embed
        response = client.post("/conversations/1/embed")

        # Should return 404 (not found) in legacy mode
        assert response.status_code == 404, \
            f"Re-embedding endpoint should not be available in legacy mode, got {response.status_code}"


def test_re_embedding_creates_new_embeddings(db, monkeypatch):
    """
    Test that re-embedding endpoint generates new embeddings.
    """
    from fastapi.testclient import TestClient
    from backend.main import app

    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    client = TestClient(app)

    # Create conversation with segments
    conversation = models.Conversation(
        title="ML Discussion",
        original_filename="test.mp3",
        file_path="/uploads/test.mp3"
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    # Add speaker and segment
    speaker = models.Speaker(
        conversation_id=conversation.id,
        original_name="SPEAKER_00",
        friendly_name="Alice"
    )
    db.add(speaker)
    db.commit()
    db.refresh(speaker)

    segment = models.TranscriptSegment(
        conversation_id=conversation.id,
        speaker_id=speaker.id,
        text="This is about machine learning and neural networks.",
        start_time="0.0",
        end_time="3.0"
    )
    db.add(segment)
    db.commit()
    db.refresh(segment)

    # Re-embed
    response = client.post(f"/conversations/{conversation.id}/embed")

    assert response.status_code in [200, 201], "Re-embedding should succeed"

    # Verify conversation embedding was created
    conv_embedding = db.query(models.ConversationEmbedding).filter(
        models.ConversationEmbedding.conversation_id == conversation.id
    ).first()

    assert conv_embedding is not None, "Conversation embedding should be created"
    assert len(conv_embedding.embedding) == 384, "Embedding should be 384-dimensional"

    # Verify segment embedding was created
    seg_embedding = db.query(models.SegmentEmbedding).filter(
        models.SegmentEmbedding.segment_id == segment.id
    ).first()

    assert seg_embedding is not None, "Segment embedding should be created"
    assert len(seg_embedding.embedding) == 384, "Segment embedding should be 384-dimensional"


# ============================================================================
# Batch Re-Embedding Tests
# ============================================================================

def test_batch_re_embedding_endpoint_exists(monkeypatch):
    """
    Test that batch re-embedding endpoint exists in HybridRAG mode.
    """
    from fastapi.testclient import TestClient
    from backend.main import app

    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    client = TestClient(app)

    # Attempt batch re-embed
    response = client.post("/conversations/batch-embed")

    # Should not return 404 (endpoint should exist)
    assert response.status_code != 404, \
        "Batch re-embedding endpoint should exist in HybridRAG mode"


def test_batch_re_embedding_processes_multiple_conversations(db, monkeypatch):
    """
    Test that batch re-embedding processes multiple conversations.
    """
    from fastapi.testclient import TestClient
    from backend.main import app

    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    client = TestClient(app)

    # Create multiple conversations with segments
    conversation_ids = []
    for i in range(3):
        conversation = models.Conversation(
            title=f"Conversation {i}",
            original_filename=f"test{i}.mp3",
            file_path=f"/uploads/test{i}.mp3"
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        conversation_ids.append(conversation.id)

        # Add speaker and segment
        speaker = models.Speaker(
            conversation_id=conversation.id,
            original_name="SPEAKER_00"
        )
        db.add(speaker)
        db.commit()
        db.refresh(speaker)

        segment = models.TranscriptSegment(
            conversation_id=conversation.id,
            speaker_id=speaker.id,
            text=f"This is conversation {i} about machine learning.",
            start_time="0.0",
            end_time="2.0"
        )
        db.add(segment)
        db.commit()

    # Batch re-embed
    response = client.post("/conversations/batch-embed")

    assert response.status_code == 200, "Batch re-embedding should succeed"

    # Verify all conversations have embeddings
    for conv_id in conversation_ids:
        conv_embedding = db.query(models.ConversationEmbedding).filter(
            models.ConversationEmbedding.conversation_id == conv_id
        ).first()

        assert conv_embedding is not None, f"Conversation {conv_id} should have embedding"


# ============================================================================
# Error Handling Tests
# ============================================================================

def test_auto_embedding_handles_empty_transcript(db, conversation_service, monkeypatch):
    """
    Test that auto-embedding handles conversations with empty transcripts gracefully.
    """
    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Create conversation with no segments
    conversation = models.Conversation(
        title="Empty",
        original_filename="empty.mp3",
        file_path="/uploads/empty.mp3"
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    # Mock transcription to return empty segments
    with patch('backend.transcription.transcribe_audio', return_value={"segments": []}):
        with patch('backend.transcription._whisper_model', MagicMock()):
            success = conversation_service.process_transcription(conversation)
            # Should fail gracefully
            assert success is False, "Should fail when no segments"

    # Verify no embeddings created
    conv_embedding = db.query(models.ConversationEmbedding).filter(
        models.ConversationEmbedding.conversation_id == conversation.id
    ).first()

    assert conv_embedding is None, "No embedding should be created for empty transcript"


def test_auto_embedding_continues_on_embedding_failure(
    db, conversation_service, sample_transcription_result, monkeypatch
):
    """
    Test that transcription succeeds even if embedding generation fails.

    Embedding generation should not block transcription - if it fails,
    transcription should still succeed and embeddings can be generated later.
    """
    # Enable HybridRAG mode
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Create conversation
    conversation = models.Conversation(
        title="Test",
        original_filename="test.mp3",
        file_path="/uploads/test.mp3"
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    # Mock transcription to succeed but embedding to fail
    with patch('backend.transcription.transcribe_audio', return_value=sample_transcription_result):
        with patch('backend.transcription._whisper_model', MagicMock()):
            with patch('backend.services.embedding_service.embed_text', side_effect=Exception("Embedding failed")):
                success = conversation_service.process_transcription(conversation)
                # Transcription should still succeed
                assert success is True, "Transcription should succeed even if embedding fails"

    # Verify segments were created
    segments = db.query(models.TranscriptSegment).filter(
        models.TranscriptSegment.conversation_id == conversation.id
    ).all()

    assert len(segments) == 3, "Segments should be created even if embedding fails"

    # Embeddings may or may not exist (depending on error handling implementation)
    # This test verifies transcription doesn't fail
