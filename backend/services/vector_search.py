"""
Vector Search Service for HybridRAG semantic search (Phase 4)

Implements cosine similarity calculation and vector-based search
for finding similar conversations and segments.
"""

import numpy as np
import time
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from backend import models
from backend.services import embedding_service
from backend.services.metrics_service import MetricsService
from backend.database import SessionLocal
import logging

logger = logging.getLogger(__name__)


# =============================================================================
# Cosine Similarity
# =============================================================================

def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """
    Calculate cosine similarity between two vectors.

    Cosine similarity measures the cosine of the angle between two vectors,
    ranging from -1 (opposite) to 1 (identical), with 0 meaning orthogonal.

    Formula: cos(θ) = (A · B) / (||A|| ||B||)

    Args:
        vec1: First vector (list of floats)
        vec2: Second vector (list of floats)

    Returns:
        float: Cosine similarity score between -1 and 1

    Raises:
        ValueError: If vectors have different dimensions
    """
    if len(vec1) != len(vec2):
        raise ValueError(
            f"Vector dimension mismatch: {len(vec1)} vs {len(vec2)}"
        )

    # Convert to numpy arrays for efficient computation
    a = np.array(vec1)
    b = np.array(vec2)

    # Calculate cosine similarity
    # dot(a, b) / (norm(a) * norm(b))
    dot_product = np.dot(a, b)
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)

    # Handle zero vectors (avoid division by zero)
    if norm_a == 0 or norm_b == 0:
        return 0.0

    similarity = dot_product / (norm_a * norm_b)

    return float(similarity)


# =============================================================================
# Search Conversations
# =============================================================================

def search_conversations(
    db: Session,
    query_embedding: List[float],
    limit: int = 10,
    threshold: float = 0.0
) -> List[Dict[str, Any]]:
    """
    Search conversations by embedding similarity.

    Retrieves all conversations with embeddings, calculates similarity
    to query embedding, and returns top results ranked by similarity.

    Args:
        db: Database session
        query_embedding: Query vector (384 floats)
        limit: Maximum number of results to return
        threshold: Minimum similarity score (0.0 to 1.0)

    Returns:
        List of result dictionaries containing:
        - conversation_id: ID of the conversation
        - similarity: Similarity score (0.0 to 1.0)
        - title: Conversation title
        - created_at: Conversation creation timestamp
    """
    # Get all conversation embeddings
    embeddings = db.query(models.ConversationEmbedding).all()

    if not embeddings:
        return []

    results = []

    for emb in embeddings:
        # Calculate similarity
        similarity = cosine_similarity(query_embedding, emb.embedding)

        # Filter by threshold
        if similarity < threshold:
            continue

        # Get conversation details
        conversation = db.query(models.Conversation).filter(
            models.Conversation.id == emb.conversation_id
        ).first()

        if conversation:
            results.append({
                'conversation_id': conversation.id,
                'similarity': similarity,
                'title': conversation.title,
                'created_at': conversation.created_at,
                'original_filename': conversation.original_filename
            })

    # Sort by similarity (descending) and apply limit
    results.sort(key=lambda x: x['similarity'], reverse=True)
    return results[:limit]


# =============================================================================
# Search Segments
# =============================================================================

def search_segments(
    db: Session,
    query_embedding: List[float],
    limit: int = 10,
    threshold: float = 0.0
) -> List[Dict[str, Any]]:
    """
    Search transcript segments by embedding similarity.

    Finds segments most similar to the query embedding.
    Useful for fine-grained search within conversations.

    Args:
        db: Database session
        query_embedding: Query vector (384 floats)
        limit: Maximum number of results to return
        threshold: Minimum similarity score (0.0 to 1.0)

    Returns:
        List of result dictionaries containing:
        - segment_id: ID of the segment
        - similarity: Similarity score
        - text: Segment text
        - conversation_id: Parent conversation ID
        - start_time: Segment start time
        - end_time: Segment end time
    """
    # Get all segment embeddings
    embeddings = db.query(models.SegmentEmbedding).all()

    if not embeddings:
        return []

    results = []

    for emb in embeddings:
        # Calculate similarity
        similarity = cosine_similarity(query_embedding, emb.embedding)

        # Filter by threshold
        if similarity < threshold:
            continue

        # Get segment details
        segment = db.query(models.TranscriptSegment).filter(
            models.TranscriptSegment.id == emb.segment_id
        ).first()

        if segment:
            results.append({
                'segment_id': segment.id,
                'similarity': similarity,
                'text': segment.text,
                'conversation_id': segment.conversation_id,
                'start_time': segment.start_time,
                'end_time': segment.end_time
            })

    # Sort by similarity (descending) and apply limit
    results.sort(key=lambda x: x['similarity'], reverse=True)
    return results[:limit]


# =============================================================================
# Search by Text Query
# =============================================================================

def search_by_text(
    db: Session,
    query_text: str,
    limit: int = 10,
    threshold: float = 0.0,
    search_type: str = "conversations"
) -> List[Dict[str, Any]]:
    """
    Search using natural language text query.

    Converts query text to embedding (with PII sanitization),
    then performs vector similarity search.

    Args:
        db: Database session
        query_text: Natural language search query
        limit: Maximum number of results
        threshold: Minimum similarity score
        search_type: "conversations" or "segments"

    Returns:
        List of search results (format depends on search_type)

    Security:
        - Automatically sanitizes PII from query text before embedding
    """
    if not query_text or not query_text.strip():
        return []

    # Track search latency (Phase 8)
    start_time = time.time()

    # Sanitize PII from query (security requirement)
    sanitized_query = embedding_service.sanitize_text(query_text)

    # Generate embedding for query
    query_embedding = embedding_service.embed_text(sanitized_query)

    if query_embedding is None:
        return []

    # Perform vector search
    if search_type == "segments":
        results = search_segments(
            db=db,
            query_embedding=query_embedding,
            limit=limit,
            threshold=threshold
        )
    else:  # Default to conversations
        results = search_conversations(
            db=db,
            query_embedding=query_embedding,
            limit=limit,
            threshold=threshold
        )

    # Calculate search latency
    search_latency_ms = (time.time() - start_time) * 1000

    # Record search metrics (Phase 8)
    metrics_db = None
    try:
        metrics_db = SessionLocal()
        metrics_service = MetricsService(metrics_db)
        metrics_service.record_event(
            event_type="search",
            event_name="search_executed",
            value=search_latency_ms,
            metadata={
                "search_type": search_type,
                "query_length": len(query_text),
                "results_count": len(results),
                "limit": limit,
                "threshold": threshold
            }
        )
    except Exception as e:
        if metrics_db:
            metrics_db.rollback()
        logger.error(f"Failed to record search metrics: {e}")
    finally:
        if metrics_db:
            metrics_db.close()

    return results


# =============================================================================
# Utility Functions
# =============================================================================

def get_top_k(results: List[Dict[str, Any]], k: int) -> List[Dict[str, Any]]:
    """
    Get top K results sorted by similarity (descending).

    Args:
        results: List of result dictionaries with 'similarity' key
        k: Number of top results to return

    Returns:
        Top K results sorted by similarity (highest first)
    """
    if not results:
        return []

    # Sort by similarity (descending)
    sorted_results = sorted(
        results,
        key=lambda x: x.get('similarity', 0),
        reverse=True
    )

    # Return top K
    return sorted_results[:k]


# =============================================================================
# Batch Operations (for future optimization)
# =============================================================================

def batch_similarity(
    query_embedding: List[float],
    embeddings: List[List[float]]
) -> List[float]:
    """
    Calculate similarity between query and multiple embeddings efficiently.

    Uses vectorized numpy operations for performance.

    Args:
        query_embedding: Query vector
        embeddings: List of embedding vectors

    Returns:
        List of similarity scores (same order as input embeddings)
    """
    if not embeddings:
        return []

    # Convert to numpy arrays
    query = np.array(query_embedding)
    emb_matrix = np.array(embeddings)

    # Vectorized cosine similarity
    # similarities = (embeddings @ query) / (||embeddings|| * ||query||)
    dot_products = np.dot(emb_matrix, query)
    query_norm = np.linalg.norm(query)
    emb_norms = np.linalg.norm(emb_matrix, axis=1)

    # Avoid division by zero
    emb_norms[emb_norms == 0] = 1

    similarities = dot_products / (emb_norms * query_norm)

    return similarities.tolist()
