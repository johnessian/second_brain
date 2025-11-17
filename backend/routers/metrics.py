"""
Metrics API endpoints for monitoring and observability (Phase 8 - Step 5)

Provides REST API access to collected metrics including:
- System summary metrics
- Embedding generation statistics
- Search performance metrics
- API cost breakdowns
- Error analytics
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime
import logging

from backend.dependencies import get_db
from backend.services.metrics_service import MetricsService
from backend import schemas

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/summary")
def get_metrics_summary(
    since: Optional[datetime] = Query(
        None,
        description="Start time for metrics (ISO 8601 format)"
    ),
    until: Optional[datetime] = Query(
        None,
        description="End time for metrics (ISO 8601 format)"
    ),
    db: Session = Depends(get_db)
):
    """
    Get overall system metrics summary.

    Returns aggregated metrics including:
    - Total events recorded
    - Total API usage
    - Total errors
    - Total cost (USD)

    Args:
        since: Optional start datetime (filters metrics from this time)
        until: Optional end datetime (filters metrics until this time)

    Returns:
        Dictionary with summary metrics
    """
    service = MetricsService(db)
    return service.get_summary(since=since, until=until)


@router.get("/embeddings")
def get_embedding_metrics(
    since: Optional[datetime] = Query(
        None,
        description="Start time for metrics (ISO 8601 format)"
    ),
    until: Optional[datetime] = Query(
        None,
        description="End time for metrics (ISO 8601 format)"
    ),
    db: Session = Depends(get_db)
):
    """
    Get embedding generation metrics.

    Returns statistics about embedding operations including:
    - Total embeddings generated
    - Average generation time
    - PII detections count
    - Batch vs single embedding counts

    Args:
        since: Optional start datetime
        until: Optional end datetime

    Returns:
        Dictionary with embedding metrics
    """
    service = MetricsService(db)
    return service.get_embedding_metrics(since=since, until=until)


@router.get("/search")
def get_search_metrics(
    since: Optional[datetime] = Query(
        None,
        description="Start time for metrics (ISO 8601 format)"
    ),
    until: Optional[datetime] = Query(
        None,
        description="End time for metrics (ISO 8601 format)"
    ),
    db: Session = Depends(get_db)
):
    """
    Get search performance metrics.

    Returns statistics about search operations including:
    - Total searches executed
    - Average search latency
    - Search types breakdown (conversations vs segments)
    - Average results per search

    Args:
        since: Optional start datetime
        until: Optional end datetime

    Returns:
        Dictionary with search metrics
    """
    service = MetricsService(db)
    return service.get_search_metrics(since=since, until=until)


@router.get("/costs")
def get_cost_metrics(
    since: Optional[datetime] = Query(
        None,
        description="Start time for metrics (ISO 8601 format)"
    ),
    until: Optional[datetime] = Query(
        None,
        description="End time for metrics (ISO 8601 format)"
    ),
    db: Session = Depends(get_db)
):
    """
    Get API cost breakdown by service.

    Returns detailed cost analysis including:
    - Total cost (USD)
    - Cost by service (OpenAI, HuggingFace, etc.)
    - Cost by endpoint
    - Total requests per service

    Args:
        since: Optional start datetime
        until: Optional end datetime

    Returns:
        Dictionary with cost metrics grouped by service
    """
    service = MetricsService(db)
    return service.get_cost_metrics(since=since, until=until)


@router.get("/errors")
def get_error_metrics(
    since: Optional[datetime] = Query(
        None,
        description="Start time for metrics (ISO 8601 format)"
    ),
    until: Optional[datetime] = Query(
        None,
        description="End time for metrics (ISO 8601 format)"
    ),
    db: Session = Depends(get_db)
):
    """
    Get error statistics and recent errors.

    Returns error analysis including:
    - Total errors
    - Errors by type
    - Errors by endpoint
    - Recent error samples (last 10)

    Args:
        since: Optional start datetime
        until: Optional end datetime

    Returns:
        Dictionary with error metrics and recent error samples
    """
    service = MetricsService(db)
    return service.get_error_metrics(since=since, until=until)
