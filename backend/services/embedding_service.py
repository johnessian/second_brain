"""
Embedding Service for HybridRAG semantic search (Phase 3)

Generates and manages vector embeddings for conversations and segments.
Uses sentence-transformers/all-MiniLM-L6-v2 (384-dimensional embeddings).
"""

import re
import time
from typing import List, Optional
from sqlalchemy.orm import Session
from backend import models
from backend.services.metrics_service import MetricsService
from backend.database import SessionLocal
import logging

logger = logging.getLogger(__name__)

# Global model cache (loaded once, reused for all embeddings)
_embedding_model = None


# =============================================================================
# PII Detection Patterns
# =============================================================================

# Email pattern
EMAIL_PATTERN = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')

# Phone patterns (various formats)
PHONE_PATTERN = re.compile(r'(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}')

# Credit card pattern (basic check for 13-19 digit sequences)
CREDIT_CARD_PATTERN = re.compile(r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4,7}\b')

# SSN pattern
SSN_PATTERN = re.compile(r'\b\d{3}-\d{2}-\d{4}\b')

# All PII patterns combined
PII_PATTERNS = [
    EMAIL_PATTERN,
    PHONE_PATTERN,
    CREDIT_CARD_PATTERN,
    SSN_PATTERN
]


# =============================================================================
# Model Loading and Caching
# =============================================================================

def get_embedding_model():
    """
    Get or load the embedding model (cached).

    Loads sentence-transformers/all-MiniLM-L6-v2 once and caches it
    for reuse across all embedding operations.

    Returns:
        SentenceTransformer model instance
    """
    global _embedding_model

    if _embedding_model is None:
        try:
            from sentence_transformers import SentenceTransformer

            logger.info("Loading embedding model: all-MiniLM-L6-v2")
            _embedding_model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
            logger.info("Embedding model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            raise

    return _embedding_model


# =============================================================================
# PII Detection and Sanitization
# =============================================================================

def detect_pii(text: str) -> bool:
    """
    Detect if text contains Personally Identifiable Information (PII).

    Checks for common PII patterns:
    - Email addresses
    - Phone numbers
    - Credit card numbers
    - Social Security Numbers (SSN)

    Args:
        text: Text to check for PII

    Returns:
        True if PII detected, False otherwise
    """
    if not text:
        return False

    for pattern in PII_PATTERNS:
        if pattern.search(text):
            return True

    return False


def sanitize_text(text: str) -> str:
    """
    Remove or mask PII from text before embedding.

    SECURITY CRITICAL: PII must be removed before creating embeddings
    to prevent leakage through semantic search.

    Replaces detected PII with masked tokens:
    - Emails → [EMAIL]
    - Phone numbers → [PHONE]
    - Credit cards → [CREDIT_CARD]
    - SSNs → [SSN]

    Args:
        text: Text to sanitize

    Returns:
        Sanitized text with PII removed/masked
    """
    if not text:
        return text

    # Replace emails
    sanitized = EMAIL_PATTERN.sub('[EMAIL]', text)

    # Replace phone numbers
    sanitized = PHONE_PATTERN.sub('[PHONE]', sanitized)

    # Replace credit cards
    sanitized = CREDIT_CARD_PATTERN.sub('[CREDIT_CARD]', sanitized)

    # Replace SSNs
    sanitized = SSN_PATTERN.sub('[SSN]', sanitized)

    return sanitized


# =============================================================================
# Text Embedding
# =============================================================================

def embed_text(text: str) -> Optional[List[float]]:
    """
    Generate embedding for text.

    Uses all-MiniLM-L6-v2 to create 384-dimensional embeddings.
    Handles long text by truncating to model's max sequence length.

    Args:
        text: Text to embed

    Returns:
        384-dimensional embedding as list of floats, or None if text is empty
    """
    if not text or not text.strip():
        return None

    try:
        # Track generation time (Phase 8)
        start_time = time.time()

        # Check for PII before embedding
        pii_detected = detect_pii(text)

        model = get_embedding_model()

        # Encode text to embedding
        # The model handles tokenization and truncation automatically
        embedding = model.encode(text, convert_to_numpy=True)

        # Calculate generation time
        generation_time_ms = (time.time() - start_time) * 1000

        # Record metrics (Phase 8)
        db = None
        try:
            db = SessionLocal()
            metrics_service = MetricsService(db)
            metrics_service.record_event(
                event_type="embedding",
                event_name="text_embedded",
                value=generation_time_ms,
                metadata={
                    "text_length": len(text),
                    "pii_detected": pii_detected,
                    "model": "all-MiniLM-L6-v2"
                }
            )
        except Exception as e:
            if db:
                db.rollback()
            logger.error(f"Failed to record embedding metrics: {e}")
        finally:
            if db:
                db.close()

        # Convert numpy array to Python list for JSON serialization
        return embedding.tolist()

    except Exception as e:
        logger.error(f"Failed to generate embedding: {e}")
        raise


def embed_batch(texts: List[str]) -> List[List[float]]:
    """
    Batch embed multiple texts for efficiency.

    Batch processing is significantly faster than individual embeddings
    when processing multiple texts.

    Args:
        texts: List of texts to embed

    Returns:
        List of embeddings (each embedding is a list of 384 floats)
    """
    if not texts:
        return []

    try:
        # Track generation time (Phase 8)
        start_time = time.time()

        # Count PII occurrences in batch
        pii_count = sum(1 for text in texts if detect_pii(text))

        model = get_embedding_model()

        # Batch encode (much faster than individual encodes)
        embeddings = model.encode(texts, convert_to_numpy=True, show_progress_bar=False)

        # Calculate generation time
        generation_time_ms = (time.time() - start_time) * 1000

        # Record metrics (Phase 8)
        db = None
        try:
            db = SessionLocal()
            metrics_service = MetricsService(db)
            metrics_service.record_event(
                event_type="embedding",
                event_name="batch_embedded",
                value=generation_time_ms,
                metadata={
                    "batch_size": len(texts),
                    "pii_detections": pii_count,
                    "model": "all-MiniLM-L6-v2",
                    "avg_time_per_text": generation_time_ms / len(texts) if texts else 0
                }
            )
        except Exception as e:
            if db:
                db.rollback()
            logger.error(f"Failed to record batch embedding metrics: {e}")
        finally:
            if db:
                db.close()

        # Convert to list of lists
        return [emb.tolist() for emb in embeddings]

    except Exception as e:
        logger.error(f"Failed to generate batch embeddings: {e}")
        raise


# =============================================================================
# Database Operations
# =============================================================================

def save_conversation_embedding(
    db: Session,
    conversation_id: int,
    embedding: List[float],
    model_name: str
) -> models.ConversationEmbedding:
    """
    Save conversation embedding to database.

    Creates a new ConversationEmbedding record. If an embedding with the
    same model already exists for this conversation, creates a new versioned
    embedding (keeps history).

    Args:
        db: Database session
        conversation_id: ID of conversation to embed
        embedding: Embedding vector (384 floats)
        model_name: Name of embedding model used

    Returns:
        Saved ConversationEmbedding instance
    """
    emb = models.ConversationEmbedding(
        conversation_id=conversation_id,
        embedding=embedding,
        embedding_model=model_name
    )

    db.add(emb)
    db.commit()
    db.refresh(emb)

    return emb


def save_segment_embedding(
    db: Session,
    segment_id: int,
    embedding: List[float],
    model_name: str
) -> models.SegmentEmbedding:
    """
    Save segment embedding to database.

    Creates a new SegmentEmbedding record.

    Args:
        db: Database session
        segment_id: ID of segment to embed
        embedding: Embedding vector (384 floats)
        model_name: Name of embedding model used

    Returns:
        Saved SegmentEmbedding instance
    """
    emb = models.SegmentEmbedding(
        segment_id=segment_id,
        embedding=embedding,
        embedding_model=model_name
    )

    db.add(emb)
    db.commit()
    db.refresh(emb)

    return emb


def get_conversation_embedding(
    db: Session,
    conversation_id: int,
    model_name: Optional[str] = None
) -> Optional[models.ConversationEmbedding]:
    """
    Retrieve conversation embedding from database.

    Gets the most recent embedding for the conversation.
    Optionally filters by model name.

    Args:
        db: Database session
        conversation_id: ID of conversation
        model_name: Optional filter by embedding model

    Returns:
        ConversationEmbedding instance or None if not found
    """
    query = db.query(models.ConversationEmbedding).filter(
        models.ConversationEmbedding.conversation_id == conversation_id
    )

    if model_name:
        query = query.filter(models.ConversationEmbedding.embedding_model == model_name)

    # Get most recent
    return query.order_by(models.ConversationEmbedding.created_at.desc()).first()
