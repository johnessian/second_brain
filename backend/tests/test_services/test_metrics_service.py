"""
Test Phase 8: Metrics Service

Tests the metrics collection and cost calculation service.
Following TDD RED-GREEN-REFACTOR methodology.

TDD Status: RED - Tests written first, should fail until service is implemented
"""

import pytest
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from backend.services.metrics_service import MetricsService, calculate_cost, MODEL_PRICING
from backend.models import MetricEvent, ApiUsage, ErrorLog
from backend.database import SessionLocal


@pytest.fixture
def db_session():
    """Provide a test database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        # Cleanup test data
        db.query(MetricEvent).delete()
        db.query(ApiUsage).delete()
        db.query(ErrorLog).delete()
        db.commit()
        db.close()


@pytest.fixture
def metrics_service(db_session):
    """Provide a MetricsService instance."""
    return MetricsService(db_session)


# =============================================================================
# Cost Calculation Tests
# =============================================================================

def test_calculate_cost_gpt35_turbo():
    """Test cost calculation for GPT-3.5-turbo."""
    cost = calculate_cost("gpt-3.5-turbo", input_tokens=1000, output_tokens=500)

    # $0.50 per 1M input, $1.50 per 1M output
    expected = (1000 * 0.50 / 1_000_000) + (500 * 1.50 / 1_000_000)

    assert cost == pytest.approx(expected, rel=1e-9)
    assert cost == pytest.approx(0.00125, rel=1e-4)


def test_calculate_cost_gpt4o():
    """Test cost calculation for GPT-4o."""
    cost = calculate_cost("gpt-4o", input_tokens=1000, output_tokens=500)

    # $5.00 per 1M input, $20.00 per 1M output
    expected = (1000 * 5.00 / 1_000_000) + (500 * 20.00 / 1_000_000)

    assert cost == pytest.approx(expected, rel=1e-9)
    assert cost == pytest.approx(0.015, rel=1e-4)


def test_calculate_cost_o1_preview():
    """Test cost calculation for o1-preview."""
    cost = calculate_cost("o1-preview", input_tokens=1000, output_tokens=500)

    # $15.00 per 1M input, $60.00 per 1M output
    expected = (1000 * 15.00 / 1_000_000) + (500 * 60.00 / 1_000_000)

    assert cost == pytest.approx(expected, rel=1e-9)
    assert cost == pytest.approx(0.045, rel=1e-4)


def test_calculate_cost_unknown_model_uses_default():
    """Test cost calculation for unknown model falls back to default."""
    cost = calculate_cost("future-model-xyz", input_tokens=1000, output_tokens=500)

    # Should use gpt-3.5-turbo pricing as fallback
    expected = (1000 * 0.50 / 1_000_000) + (500 * 1.50 / 1_000_000)

    assert cost == pytest.approx(expected, rel=1e-9)


def test_calculate_cost_o5_family_inference():
    """Test cost calculation for new o5 model infers from o1 family."""
    cost = calculate_cost("o5", input_tokens=1000, output_tokens=500)

    # Should infer o1-preview pricing
    expected = (1000 * 15.00 / 1_000_000) + (500 * 60.00 / 1_000_000)

    assert cost == pytest.approx(expected, rel=1e-9)


# =============================================================================
# Metric Event Recording Tests
# =============================================================================

def test_record_metric_event(metrics_service, db_session):
    """Test recording a basic metric event."""
    metrics_service.record_event(
        event_type="embedding",
        event_name="text_embedded",
        value=52.3,
        metadata={"text_length": 100, "pii_detected": False}
    )

    events = db_session.query(MetricEvent).all()

    assert len(events) == 1
    assert events[0].event_type == "embedding"
    assert events[0].event_name == "text_embedded"
    assert events[0].value == 52.3
    assert events[0].event_metadata["text_length"] == 100


def test_record_event_without_value(metrics_service, db_session):
    """Test recording event without numeric value."""
    metrics_service.record_event(
        event_type="search",
        event_name="search_executed",
        metadata={"query": "test", "results": 5}
    )

    events = db_session.query(MetricEvent).all()

    assert len(events) == 1
    assert events[0].value is None
    assert events[0].event_metadata["query"] == "test"


def test_record_multiple_events(metrics_service, db_session):
    """Test recording multiple events."""
    for i in range(5):
        metrics_service.record_event(
            event_type="embedding",
            event_name="segment_embedded",
            value=50.0 + i
        )

    events = db_session.query(MetricEvent).all()

    assert len(events) == 5


# =============================================================================
# API Usage Recording Tests
# =============================================================================

def test_record_api_usage(metrics_service, db_session):
    """Test recording API usage with cost."""
    metrics_service.record_api_usage(
        service="openai",
        endpoint="chat/gpt-4o",
        tokens=1500,
        cost=0.015
    )

    usage_records = db_session.query(ApiUsage).all()

    assert len(usage_records) == 1
    assert usage_records[0].service == "openai"
    assert usage_records[0].endpoint == "chat/gpt-4o"
    assert usage_records[0].tokens_used == 1500
    assert float(usage_records[0].cost_usd) == pytest.approx(0.015, rel=1e-6)


def test_record_api_usage_with_metadata(metrics_service, db_session):
    """Test recording API usage with request metadata."""
    metrics_service.record_api_usage(
        service="openai",
        endpoint="chat/o1-preview",
        tokens=2000,
        cost=0.045,
        metadata={"model": "o1-preview", "conversation_id": 123}
    )

    usage_records = db_session.query(ApiUsage).all()

    assert len(usage_records) == 1
    assert usage_records[0].request_metadata["model"] == "o1-preview"
    assert usage_records[0].request_metadata["conversation_id"] == 123


# =============================================================================
# Error Logging Tests
# =============================================================================

def test_record_error(metrics_service, db_session):
    """Test recording error with stack trace."""
    metrics_service.record_error(
        endpoint="/conversations/123/summarize",
        error_type="OpenAIError",
        error_message="Rate limit exceeded",
        status_code=500,
        stack_trace="Traceback (most recent call last):\n  File..."
    )

    error_logs = db_session.query(ErrorLog).all()

    assert len(error_logs) == 1
    assert error_logs[0].endpoint == "/conversations/123/summarize"
    assert error_logs[0].error_type == "OpenAIError"
    assert error_logs[0].error_message == "Rate limit exceeded"
    assert "Traceback" in error_logs[0].stack_trace


def test_record_error_with_request_data(metrics_service, db_session):
    """Test recording error with sanitized request data."""
    metrics_service.record_error(
        endpoint="/search",
        error_type="ValueError",
        error_message="Invalid query parameter",
        status_code=400,
        request_data={"query": "test", "limit": -1}
    )

    error_logs = db_session.query(ErrorLog).all()

    assert len(error_logs) == 1
    assert error_logs[0].request_data["query"] == "test"
    assert error_logs[0].request_data["limit"] == -1


# =============================================================================
# Latency Tracking Tests
# =============================================================================

def test_record_latency(metrics_service, db_session):
    """Test recording operation latency."""
    metrics_service.record_latency("embedding_generation", 125.5)

    events = db_session.query(MetricEvent).filter(
        MetricEvent.event_type == "latency"
    ).all()

    assert len(events) == 1
    assert events[0].event_name == "embedding_generation"
    assert events[0].value == 125.5


# =============================================================================
# Aggregation Tests
# =============================================================================

def test_get_summary_metrics(metrics_service, db_session):
    """Test getting summary metrics."""
    # Record some test data
    metrics_service.record_event("embedding", "generated", value=50.0)
    metrics_service.record_event("search", "executed", value=100.0)
    metrics_service.record_api_usage("openai", "chat/gpt-4o", 1000, 0.010)
    metrics_service.record_error("/test", "TestError", "Test message", status_code=500)

    summary = metrics_service.get_summary()

    assert summary["total_events"] >= 2
    assert summary["total_api_usage"] >= 1
    assert summary["total_errors"] >= 1
    assert summary["total_cost_usd"] >= 0.010


def test_get_embedding_metrics(metrics_service, db_session):
    """Test getting embedding-specific metrics."""
    # Record embedding events
    for i in range(10):
        metrics_service.record_event(
            "embedding",
            "segment_embedded",
            value=50.0 + i,
            metadata={"pii_detected": i % 3 == 0}
        )

    embedding_metrics = metrics_service.get_embedding_metrics()

    assert embedding_metrics["total_embeddings"] == 10
    assert embedding_metrics["average_generation_time_ms"] >= 50.0
    assert embedding_metrics["pii_detections"] >= 3  # Every 3rd has PII


def test_get_search_metrics(metrics_service, db_session):
    """Test getting search-specific metrics."""
    # Record search events
    for i in range(5):
        metrics_service.record_event(
            "search",
            "search_executed",
            value=80.0 + i * 10,
            metadata={"results_count": i + 1}
        )

    search_metrics = metrics_service.get_search_metrics()

    assert search_metrics["total_searches"] == 5
    assert search_metrics["average_latency_ms"] >= 80.0


def test_get_cost_metrics(metrics_service, db_session):
    """Test getting cost metrics grouped by service."""
    # Record API usage
    metrics_service.record_api_usage("openai", "chat/gpt-4o", 1000, 0.015)
    metrics_service.record_api_usage("openai", "chat/gpt-3.5-turbo", 2000, 0.003)
    metrics_service.record_api_usage("openai", "chat/o1-preview", 1500, 0.045)

    cost_metrics = metrics_service.get_cost_metrics()

    assert cost_metrics["total_cost_usd"] >= 0.063
    assert "openai" in cost_metrics["costs_by_service"]
    assert cost_metrics["costs_by_service"]["openai"]["total_requests"] == 3


def test_get_error_metrics(metrics_service, db_session):
    """Test getting error metrics."""
    # Record errors
    metrics_service.record_error("/api/v1/test", "ValueError", "Invalid input", status_code=400)
    metrics_service.record_error("/api/v1/test", "ValueError", "Another error", status_code=400)
    metrics_service.record_error("/api/v1/other", "KeyError", "Missing key", status_code=500)

    error_metrics = metrics_service.get_error_metrics()

    assert error_metrics["total_errors"] == 3
    assert error_metrics["errors_by_type"]["ValueError"] == 2
    assert error_metrics["errors_by_type"]["KeyError"] == 1


# =============================================================================
# Time Range Filtering Tests
# =============================================================================

def test_get_metrics_with_time_range(metrics_service, db_session):
    """Test filtering metrics by time range."""
    # This will be implemented in the service
    # For now, ensure the method signature exists

    since = datetime.now(timezone.utc) - timedelta(hours=1)
    until = datetime.now(timezone.utc)

    summary = metrics_service.get_summary(since=since, until=until)

    assert "total_events" in summary
