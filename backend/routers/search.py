"""
Search routes for semantic search using vector embeddings.

Provides HybridRAG search capabilities for conversations and transcript segments.
This router is feature-flag gated - only available when HYBRIDRAG_ENABLED=true.

Phase 5: Search API Integration
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Literal, List
import logging
import os

from backend import schemas, models
from backend.dependencies import get_db
from backend.services import vector_search
from backend.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="", tags=["search"])


def check_hybridrag_enabled():
    """
    Dependency to check if HybridRAG mode is enabled.

    Raises HTTPException if not enabled (feature flag gating).
    Checks environment variable directly to support testing with monkeypatch.
    """
    # Check environment variable directly (allows testing with monkeypatch)
    enabled = os.getenv("HYBRIDRAG_ENABLED", "false").lower() in ("true", "1", "yes")

    if not enabled:
        raise HTTPException(
            status_code=404,
            detail="Search endpoint not available. Enable HybridRAG mode to use this feature."
        )


@router.get(
    "/search",
    response_model=schemas.SearchResponse,
    dependencies=[Depends(check_hybridrag_enabled)]
)
def search(
    q: str = Query(..., description="Search query text"),
    type: Literal["conversations", "segments"] = Query(
        "conversations",
        description="Search type: 'conversations' or 'segments'"
    ),
    limit: int = Query(10, ge=1, le=100, description="Maximum number of results"),
    threshold: float = Query(0.0, ge=-1.0, le=1.0, description="Minimum similarity threshold"),
    db: Session = Depends(get_db)
):
    """
    Semantic search for conversations or transcript segments.

    **HybridRAG Mode Only**: This endpoint is only available when HYBRIDRAG_ENABLED=true.

    Uses vector embeddings to find semantically similar content based on natural language queries.
    Automatically sanitizes PII from search queries before processing.

    Args:
        q: Search query text (required)
        type: Search type - 'conversations' or 'segments' (default: conversations)
        limit: Maximum number of results to return (default: 10, max: 100)
        threshold: Minimum similarity score (default: 0.0, range: -1.0 to 1.0)

    Returns:
        SearchResponse with results ranked by similarity

    Raises:
        HTTPException 400: If query is empty
        HTTPException 404: If HybridRAG mode is disabled
    """
    # Validate query
    if not q or not q.strip():
        raise HTTPException(
            status_code=400,
            detail="Search query cannot be empty"
        )

    # Perform search
    try:
        results = vector_search.search_by_text(
            db=db,
            query_text=q,
            limit=limit,
            threshold=threshold,
            search_type=type
        )

        # Format results based on search type
        if type == "conversations":
            formatted_results = []
            for result in results:
                # Get conversation details
                conv = db.query(models.Conversation).filter(
                    models.Conversation.id == result['conversation_id']
                ).first()

                if conv:
                    formatted_results.append(
                        schemas.ConversationSearchResult(
                            conversation_id=result['conversation_id'],
                            similarity=result['similarity'],
                            title=conv.title,
                            original_filename=conv.original_filename,
                            created_at=conv.created_at
                        )
                    )
        else:  # segments
            formatted_results = []
            for result in results:
                # Get segment details
                segment = db.query(models.TranscriptSegment).filter(
                    models.TranscriptSegment.id == result['segment_id']
                ).first()

                if segment:
                    # Get speaker name
                    speaker_name = None
                    if segment.speaker:
                        speaker_name = segment.speaker.friendly_name or segment.speaker.original_name

                    formatted_results.append(
                        schemas.SegmentSearchResult(
                            segment_id=result['segment_id'],
                            conversation_id=segment.conversation_id,
                            similarity=result['similarity'],
                            text=segment.text,
                            start_time=segment.start_time,
                            end_time=segment.end_time,
                            speaker_name=speaker_name
                        )
                    )

        return schemas.SearchResponse(
            results=formatted_results,
            query=q,
            search_type=type,
            limit=limit,
            threshold=threshold
        )

    except Exception as e:
        logger.error(f"Search error: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Search failed: {str(e)}"
        )
