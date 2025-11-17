# Phase 9+ Requirements - Future Enhancements

**Created**: 2025-01-17
**Status**: Planning
**Context**: Requirements gathered during Phase 8 test review

---

## Overview

This document captures requirements for future phases that were identified during Phase 8 (Monitoring & Observability) but deferred to maintain project momentum. These requirements represent a significant architectural evolution of the system.

---

## Phase 9: Advanced Error Handling & Request Queue System

### 9.1 OpenAI Error Handling & Retry Queue

**Requirement**: Handle OpenAI API errors gracefully with automatic retry capabilities.

**Current Behavior**: Requests fail immediately on OpenAI errors.

**Desired Behavior**:
- **Rate Limit Errors**: Queue request for automatic retry when rate limit renews
- **Invalid API Key**: Queue request and notify user to update credentials
- **Network Errors**: Retry with exponential backoff

**Implementation Requirements**:
```python
# Queue system for failed requests
class RequestQueue:
    - store_failed_request(request_data, error_type, retry_after)
    - auto_retry_on_conditions_met()
    - notify_user_of_persistent_failures()
```

**Architecture**:
- Use database table `failed_requests` with columns: id, request_type, request_data, error_type, retry_after, attempts, created_at
- Background worker to process queue periodically
- User notification system for persistent failures

---

### 9.2 Protocol Version Tracking & Hijack Detection

**Requirement**: Detect unexpected OpenAI response structures and handle protocol changes.

**Current Behavior**: Crashes on unexpected response structure.

**Desired Behavior**:
1. **Expected Protocol Changes**: Queue request, notify user to update application
2. **Completely Unexpected Responses**: Log as potential hijack, alert user with high priority
3. **Version Tracking**: Store OpenAI protocol version in config, compare on each request

**Implementation Requirements**:
```python
# Protocol version management
OPENAI_PROTOCOL_VERSION = "2025-01"  # From config file

def validate_response_structure(response):
    if response.version != OPENAI_PROTOCOL_VERSION:
        if is_known_future_version(response.version):
            queue_for_upgrade()
        else:
            log_potential_hijack()
            alert_user_security_warning()
```

**Security Considerations**:
- Log full response for analysis (sanitized)
- Include network metadata (IP, TLS fingerprint)
- Rate limit security alerts to avoid spam

---

### 9.3 Input Validation & Malicious Request Logging

**Requirement**: Detect and handle invalid/malicious inputs silently with logging.

**Current Behavior**: No validation, potentially processes malicious inputs.

**Desired Behavior**:
- **Invalid Model Names**: Contains special characters like `<script>`, `/`, `..`
- **Invalid max_tokens**: Negative, zero, or absurdly large (> 1,000,000)
- **Action**: Silently drop request, log for review, return generic error to user

**Implementation Requirements**:
```python
# Input validation
def validate_model_parameter(model: str) -> bool:
    if not re.match(r'^[a-z0-9\-\.]+$', model):
        log_malicious_request(model, "invalid_characters")
        return False
    if model.startswith(('.', '-')) or model.endswith(('.', '-')):
        log_malicious_request(model, "suspicious_pattern")
        return False
    return True

def validate_max_tokens(tokens: int) -> bool:
    if tokens <= 0 or tokens > 1_000_000:
        log_malicious_request(tokens, "invalid_range")
        return False
    return True
```

**Logging Schema**:
```sql
CREATE TABLE malicious_requests (
    id INTEGER PRIMARY KEY,
    endpoint TEXT,
    parameter_name TEXT,
    parameter_value TEXT,  -- Sanitized
    attack_type TEXT,      -- XSS, SQL injection, etc.
    source_ip TEXT,
    user_agent TEXT,
    created_at TIMESTAMP
);
```

---

## Phase 10: Metrics Buffering & Resilience

### 10.1 Metrics Queue System

**Requirement**: Buffer metrics when database is unavailable.

**Current Behavior**: Metrics lost if database write fails.

**Desired Behavior**:
- In-memory buffer (ring buffer, max 10,000 events)
- Automatic flush when database becomes available
- Graceful degradation (discard oldest if buffer full)

**Implementation Options**:
- **Simple**: In-memory queue with periodic flush
- **Advanced**: SNS/SQS-like system with persistent queue (overkill for current scale)

**Recommendation**: Start simple, evolve to SNS/SQS if needed.

**Implementation Requirements**:
```python
class MetricsBuffer:
    def __init__(self, max_size=10000):
        self.buffer = deque(maxlen=max_size)
        self.flush_interval = 60  # seconds

    def add(self, metric_event):
        self.buffer.append(metric_event)
        if len(self.buffer) > self.max_size * 0.9:
            self.try_flush()

    def try_flush(self):
        try:
            db = SessionLocal()
            for event in self.buffer:
                metrics_service.record_event(**event)
            db.commit()
            self.buffer.clear()
        except Exception:
            # Keep in buffer, try again later
            pass
```

---

### 10.2 Non-JSON-Serializable Metadata Handling

**Requirement**: Handle complex objects in metadata that can't be serialized to JSON.

**Current Behavior**: Crashes or loses data on non-serializable objects.

**Desired Behavior**:
1. Dump non-serializable object to temporary file
2. Protect temp file from scheduled deletion (mark as important)
3. Reference file path in metadata JSON
4. Auto-delete temp files after 60 days based on timestamp

**Implementation Requirements**:
```python
import pickle
from pathlib import Path
from datetime import datetime, timedelta

TEMP_METADATA_DIR = Path("/var/app/temp_metadata")
RETENTION_DAYS = 60

def handle_non_serializable_metadata(metadata: dict) -> dict:
    serializable = {}
    temp_files = []

    for key, value in metadata.items():
        try:
            json.dumps(value)  # Test serializability
            serializable[key] = value
        except (TypeError, ValueError):
            # Dump to temp file
            file_path = TEMP_METADATA_DIR / f"{datetime.utcnow().timestamp()}_{key}.pkl"
            with open(file_path, 'wb') as f:
                pickle.dump(value, f)

            serializable[f"{key}_file"] = str(file_path)
            temp_files.append(file_path)

    # Mark files as protected
    for file_path in temp_files:
        mark_as_protected(file_path, days=RETENTION_DAYS)

    return serializable

def cleanup_old_temp_files():
    """Background job to cleanup temp files older than 60 days."""
    cutoff = datetime.utcnow() - timedelta(days=RETENTION_DAYS)
    for file_path in TEMP_METADATA_DIR.glob("*.pkl"):
        if datetime.fromtimestamp(file_path.stat().st_mtime) < cutoff:
            file_path.unlink()
```

**Database Schema Update**:
```sql
CREATE TABLE temp_metadata_files (
    id INTEGER PRIMARY KEY,
    file_path TEXT UNIQUE,
    created_at TIMESTAMP,
    protected_until TIMESTAMP,
    referenced_by TEXT  -- event_id or log_id
);
```

---

### 10.3 Large Request Body Handling (DoS Protection)

**Requirement**: Handle extremely large request bodies without crashing or consuming excessive resources.

**Current Behavior**: Potentially vulnerable to DoS via large payloads.

**Desired Behavior**:
- Same as non-serializable metadata: dump to temp file, reference in metadata
- Enforce max request size limit (e.g., 100MB)
- Log suspected DoS attempts

**Implementation Requirements**:
```python
from fastapi import Request, HTTPException

MAX_REQUEST_SIZE = 100 * 1024 * 1024  # 100MB

async def validate_request_size(request: Request):
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > MAX_REQUEST_SIZE:
        log_potential_dos(request)
        raise HTTPException(status_code=413, detail="Request too large")
```

---

## Phase 11: Cost Validation & Edge Cases

### 11.1 Token Count Validation

**Requirement**: Validate token counts from OpenAI responses.

**Current Behavior**: Trusts OpenAI response without validation.

**Desired Behavior**:
- Negative tokens: Log as error, use 0 for cost calculation
- Zero tokens: Valid (empty response), log warning
- Absurdly large (> 1M): Log as suspicious, validate response

**Implementation Requirements**:
```python
def validate_token_counts(prompt_tokens: int, completion_tokens: int, model: str):
    MAX_REASONABLE_TOKENS = {
        "gpt-3.5-turbo": 16_000,
        "gpt-4": 128_000,
        "o1": 200_000,
    }

    if prompt_tokens < 0 or completion_tokens < 0:
        logger.error(f"Negative token count: {prompt_tokens}/{completion_tokens}")
        return max(0, prompt_tokens), max(0, completion_tokens)

    max_tokens = MAX_REASONABLE_TOKENS.get(model, 200_000)
    if prompt_tokens + completion_tokens > max_tokens:
        logger.warning(f"Unusually high token count: {prompt_tokens + completion_tokens}")

    return prompt_tokens, completion_tokens
```

---

## Phase 12: Test Infrastructure Improvements

### 12.1 Fix Error Logging Test Session Isolation

**Issue**: Middleware error logging tests fail due to database session isolation.

**Root Cause**: Test session and middleware session don't see each other's uncommitted changes.

**Solution Options**:
1. Use test database with READ UNCOMMITTED isolation level
2. Add `db_session.expire_all()` before assertions
3. Use shared session manager for tests
4. Switch to integration tests with API calls only

**Recommended Approach**: Option 2 (expire_all) for unit tests, Option 4 for integration tests.

**Implementation**:
```python
def test_middleware_captures_http_exceptions(client, db_session):
    response = client.get("/test/error")
    assert response.status_code == 400

    # Refresh session to see middleware commits
    db_session.expire_all()

    error_logs = db_session.query(ErrorLog).all()
    assert len(error_logs) == 1
```

---

## Phase 13: Health Check Consolidation

**Current State**: Multiple health check endpoint patterns exist:
- `/health` - General health
- `/health/ready` - Readiness probe
- `/healthz`, `/ready`, `/alive`, `/livez` - Kubernetes conventions

**Requirement Clarification Needed**: Which endpoints should actually exist vs. just be excluded from metrics?

**Questions for User**:
1. Should we implement all Kubernetes health check endpoints?
2. What should each endpoint specifically check?
3. Or should we just exclude patterns from metrics without implementing them?

---

## Implementation Priority

### High Priority (Phase 9)
1. Input validation & malicious request logging (security critical)
2. OpenAI error handling with queue system (user experience)
3. Protocol version tracking (forward compatibility)

### Medium Priority (Phase 10)
4. Metrics buffering (resilience)
5. Non-serializable metadata handling (robustness)
6. DoS protection for large requests (security)

### Low Priority (Phase 11-12)
7. Token count edge case validation (defensive programming)
8. Test session isolation fixes (developer experience)

### Planning Required (Phase 13)
9. Health check consolidation (needs requirements clarification)

---

## Estimated Effort

**Phase 9**: 2-3 weeks (complex architecture)
**Phase 10**: 1-2 weeks (buffering and file management)
**Phase 11**: 3-5 days (validation logic)
**Phase 12**: 2-3 days (test fixes)
**Phase 13**: TBD (pending requirements)

**Total**: 5-7 weeks for complete implementation

---

## Success Criteria

Each phase complete when:
- ✅ All requirements implemented with tests
- ✅ No regressions in existing functionality
- ✅ Documentation updated
- ✅ Performance impact < 5% on request latency
- ✅ Security review passed (for Phases 9-10)

---

## Notes for Future Implementation

- Use TDD approach for all new features
- Start with simplest solution, evolve if needed
- Consider scalability (current system: single server, future: distributed)
- Document all security assumptions
- Include migration guides for breaking changes

---

**Next Steps**: Review and prioritize requirements with user before starting Phase 9.
