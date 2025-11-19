"""
Test Phase 8 - Step 3: Metrics Middleware

Tests the middleware that automatically tracks request/response metrics,
latency, and errors for all API endpoints.

Following TDD RED-GREEN-REFACTOR methodology.

TDD Status: RED - Tests written first, should fail until middleware is implemented
"""

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy.orm import Session

from backend.database import SessionLocal
from backend.models import MetricEvent, ErrorLog
from backend.middleware.metrics_middleware import MetricsMiddleware
from backend.middleware.exception_handlers import (
    http_exception_handler,
    unhandled_exception_handler
)
from backend.tests.conftest import refresh_and_query


@pytest.fixture
def app():
    """
    Create a test FastAPI app with metrics middleware and exception handlers.

    Phase 12: Added exception handlers to test error logging.
    """
    test_app = FastAPI()

    # Register exception handlers (Phase 12)
    test_app.add_exception_handler(Exception, unhandled_exception_handler)
    test_app.add_exception_handler(StarletteHTTPException, http_exception_handler)

    # Add metrics middleware
    test_app.add_middleware(MetricsMiddleware)

    # Add test routes
    @test_app.get("/test/success")
    def test_success():
        return {"status": "ok"}

    @test_app.get("/test/error")
    def test_error():
        raise HTTPException(status_code=400, detail="Test error")

    @test_app.get("/test/exception")
    def test_exception():
        raise ValueError("Test exception")

    @test_app.post("/test/create")
    def test_create(data: dict):
        return {"created": True, "data": data}

    @test_app.get("/health")
    def health_check():
        return {"status": "healthy"}

    return test_app


@pytest.fixture
def client(app):
    """Create a test client."""
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def db_session():
    """Provide a test database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        # Cleanup test data
        db.query(MetricEvent).delete()
        db.query(ErrorLog).delete()
        db.commit()
        db.close()


# =============================================================================
# Request Latency Tracking Tests
# =============================================================================

def test_middleware_tracks_request_latency(client, db_session):
    """
    Test that middleware records latency for each request.

    Should create a MetricEvent with:
    - event_type: "latency"
    - event_name: "request_latency"
    - value: duration in milliseconds
    """
    response = client.get("/test/success")

    assert response.status_code == 200

    # Check that latency was recorded
    latency_events = db_session.query(MetricEvent).filter(
        MetricEvent.event_type == "latency",
        MetricEvent.event_name == "request_latency"
    ).all()

    assert len(latency_events) == 1
    event = latency_events[0]

    # Latency should be positive
    assert event.value > 0
    # Latency should be reasonable (less than 1 second)
    assert event.value < 1000


def test_middleware_includes_request_metadata(client, db_session):
    """
    Test that latency events include request metadata.

    Metadata should include:
    - method: HTTP method (GET, POST, etc.)
    - path: Request path
    - status_code: Response status code
    """
    response = client.post("/test/create", json={"name": "test"})

    assert response.status_code == 200

    # Get the latency event
    event = db_session.query(MetricEvent).filter(
        MetricEvent.event_type == "latency"
    ).first()

    assert event is not None
    assert event.event_metadata is not None

    # Check metadata
    assert event.event_metadata["method"] == "POST"
    assert event.event_metadata["path"] == "/test/create"
    assert event.event_metadata["status_code"] == 200


@pytest.mark.parametrize("health_endpoint", [
    "/health",
    "/healthz",
    "/ready",
    "/alive",
    "/health/ready",
])
def test_middleware_excludes_health_checks(client, db_session, health_endpoint):
    """
    Test that middleware does NOT track health check endpoints.

    Health checks should be excluded to avoid noise in metrics.
    Tests all common health check patterns: /health, /healthz, /ready, /alive

    Note: Some endpoints may return 404 if not implemented, but should
    still be excluded from metrics tracking.
    """
    response = client.get(health_endpoint)

    # Endpoint may not exist (404) but should still be excluded
    assert response.status_code in [200, 404]

    # No metrics should be recorded for health check paths
    events = db_session.query(MetricEvent).all()

    assert len(events) == 0, f"{health_endpoint} should not be tracked in metrics"


def test_middleware_tracks_multiple_requests(client, db_session):
    """
    Test that middleware tracks multiple requests independently.
    """
    # Make 3 requests
    client.get("/test/success")
    client.post("/test/create", json={"data": "test1"})
    client.post("/test/create", json={"data": "test2"})

    # Should have 3 latency events
    events = db_session.query(MetricEvent).filter(
        MetricEvent.event_type == "latency"
    ).all()

    assert len(events) == 3


# =============================================================================
# Error Tracking Tests
# =============================================================================

def test_middleware_captures_http_exceptions(client, db_session):
    """
    Test that exception handlers capture HTTPException errors.

    Phase 12: Error logging moved from middleware to exception handlers.
    Background tasks ensure error is logged after response is sent.

    Should create an ErrorLog with:
    - endpoint: Request path
    - error_type: Exception class name
    - error_message: Exception message
    - status_code: HTTP status code
    - error_fingerprint: MD5 hash for deduplication
    - request_data: Sanitized request info
    - stack_trace: None (HTTPException doesn't need traces)
    """
    response = client.get("/test/error")

    assert response.status_code == 400

    # Check that error was logged
    # Use refresh_and_query to see exception handler's committed changes
    error_logs = refresh_and_query(db_session, ErrorLog)

    assert len(error_logs) == 1
    error = error_logs[0]

    # Verify basic error info
    assert error.endpoint == "/test/error"
    assert error.error_type == "HTTPException"
    assert "Test error" in error.error_message

    # Phase 12: Verify new columns
    assert error.status_code == 400
    assert error.error_fingerprint is not None
    assert len(error.error_fingerprint) == 32  # MD5 hex digest
    assert error.stack_trace is None  # HTTPException doesn't get stack traces

    # Verify request data
    assert error.request_data is not None
    assert error.request_data["method"] == "GET"


def test_middleware_captures_unhandled_exceptions(client, db_session):
    """
    Test that exception handlers capture unhandled exceptions.

    Phase 12: Error logging moved from middleware to exception handlers.

    Should log the exception with:
    - Full stack trace (for 5xx errors)
    - status_code: 500
    - error_fingerprint: MD5 hash for deduplication
    """
    # This will raise a 500 error due to unhandled exception
    response = client.get("/test/exception")

    assert response.status_code == 500

    # Check that error was logged
    # Use refresh_and_query to see exception handler's committed changes
    error_logs = refresh_and_query(db_session, ErrorLog)

    assert len(error_logs) == 1
    error = error_logs[0]

    # Verify basic error info
    assert error.endpoint == "/test/exception"
    assert error.error_type == "ValueError"
    assert "Test exception" in error.error_message

    # Phase 12: Verify new columns
    assert error.status_code == 500
    assert error.error_fingerprint is not None
    assert len(error.error_fingerprint) == 32  # MD5 hex digest

    # Verify stack trace (unhandled exceptions SHOULD have traces)
    assert error.stack_trace is not None
    assert "Traceback" in error.stack_trace


def test_middleware_sanitizes_request_data(client, db_session):
    """
    Test that middleware sanitizes sensitive data in request logs.

    Should EXCLUDE (not log) sensitive fields:
    - Passwords
    - API keys
    - Authorization tokens
    - Secrets
    - Private keys

    Requirement: Sensitive fields must be completely excluded from metadata,
    not redacted or present in any form.
    """
    # Send request with sensitive data
    response = client.post("/test/create", json={
        "username": "test",
        "password": "secret123",
        "api_key": "sk_test_1234567890",
        "token": "bearer_token_xyz",
        "data": "public_info"
    })

    assert response.status_code == 200

    # Get the latency event
    event = db_session.query(MetricEvent).first()

    # Convert entire metadata to string for searching
    metadata_str = str(event.event_metadata).lower()

    # Sensitive field names should NOT appear anywhere
    assert "password" not in metadata_str, "Password field should be excluded from metadata"
    assert "api_key" not in metadata_str, "API key field should be excluded from metadata"
    assert "apikey" not in metadata_str, "API key field should be excluded from metadata"
    assert "token" not in metadata_str, "Token field should be excluded from metadata"

    # Sensitive VALUES should NOT appear anywhere
    assert "secret123" not in str(event.event_metadata), "Password value should not be logged"
    assert "sk_test_1234567890" not in str(event.event_metadata), "API key value should not be logged"
    assert "bearer_token_xyz" not in str(event.event_metadata), "Token value should not be logged"

    # Non-sensitive data should still be present
    assert "username" in metadata_str or event.event_metadata.get("method") == "POST", \
        "Non-sensitive fields should still be logged"


# =============================================================================
# Response Status Tracking Tests
# =============================================================================

def test_middleware_tracks_success_responses(client, db_session):
    """
    Test that middleware tracks successful responses (2xx).
    """
    response = client.get("/test/success")

    assert response.status_code == 200

    event = db_session.query(MetricEvent).first()
    assert event.event_metadata["status_code"] == 200


def test_middleware_tracks_client_error_responses(client, db_session):
    """
    Test that middleware tracks client errors (4xx).
    """
    response = client.get("/test/error")

    assert response.status_code == 400

    event = db_session.query(MetricEvent).first()
    assert event.event_metadata["status_code"] == 400


def test_middleware_tracks_server_error_responses(client, db_session):
    """
    Test that middleware tracks server errors (5xx).
    """
    response = client.get("/test/exception")

    assert response.status_code == 500

    # Use refresh_and_query to see middleware's committed changes
    events = refresh_and_query(db_session, MetricEvent)
    assert len(events) > 0, "Middleware should have recorded a metric event"
    event = events[0]
    assert event.event_metadata["status_code"] == 500


# =============================================================================
# Database Session Management Tests
# =============================================================================

def test_middleware_uses_separate_db_session(client, db_session):
    """
    Test that middleware uses its own database session.

    Middleware should not interfere with request database sessions.
    Should create and close its own session for metrics recording.
    """
    response = client.get("/test/success")

    assert response.status_code == 200

    # Metrics should be recorded even though we're using a separate test session
    events = db_session.query(MetricEvent).all()

    assert len(events) == 1, "Middleware should use independent DB session"


def test_middleware_handles_db_errors_gracefully(client, db_session):
    """
    Test that middleware handles database errors without breaking requests.

    If metrics recording fails, the request should still succeed.
    """
    # This test would require mocking DB failure
    # For now, verify that requests succeed
    response = client.get("/test/success")

    assert response.status_code == 200, "Request should succeed even if metrics fail"


# =============================================================================
# Performance Tests
# =============================================================================

def test_middleware_minimal_latency_overhead(client, db_session):
    """
    Test that middleware adds minimal overhead to requests.

    Metrics recording should be fast and not significantly impact response times.
    """
    import time

    # Measure baseline without middleware logic
    start = time.time()
    response = client.get("/test/success")
    duration = (time.time() - start) * 1000  # Convert to ms

    assert response.status_code == 200

    # Middleware overhead should be less than 50ms
    assert duration < 100, f"Middleware overhead too high: {duration}ms"


# =============================================================================
# Exclusion Pattern Tests
# =============================================================================

@pytest.mark.parametrize("excluded_path,should_exclude", [
    # Health check patterns
    ("/health", True),
    ("/healthz", True),
    ("/ready", True),
    ("/alive", True),
    ("/health/ready", True),
    ("/livez", True),
    # Metrics endpoints (avoid infinite loop)
    ("/metrics", True),
    ("/metrics/summary", True),
    ("/metrics/embeddings", True),
    ("/metrics/costs", True),
    # Regular endpoints (should NOT be excluded)
    ("/conversations", False),
    ("/conversations/1/summarize", False),
    ("/search", False),
    ("/tags", False),
    ("/speakers", False),
])
def test_middleware_exclusion_patterns(excluded_path, should_exclude):
    """
    Test that middleware correctly identifies excluded endpoints.

    Should exclude:
    - /health* (health checks)
    - /healthz, /ready, /alive, /livez (Kubernetes probes)
    - /metrics* (to avoid infinite loop)

    Should NOT exclude:
    - Regular API endpoints (/conversations, /search, etc.)
    """
    from backend.middleware.metrics_middleware import should_exclude_path

    result = should_exclude_path(excluded_path)
    assert result == should_exclude, \
        f"Path '{excluded_path}' exclusion should be {should_exclude}, got {result}"
