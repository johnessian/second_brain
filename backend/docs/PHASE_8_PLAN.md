# Phase 8: Monitoring & Observability - Implementation Plan

**Status**: Planning
**Estimated Time**: 3 days
**Approach**: TDD (RED-GREEN-REFACTOR)

---

## Overview

Add comprehensive monitoring and observability for HybridRAG system to track:
1. Embedding generation metrics
2. Search performance
3. Error rates
4. API usage analytics
5. Cost tracking (OpenAI API)

---

## Goals

### Primary Goals
- ✅ Track embedding generation performance and failures
- ✅ Monitor search latency and result quality
- ✅ Detect error patterns and rates
- ✅ Measure API usage and costs
- ✅ Provide actionable metrics via API

### Non-Goals
- ❌ External monitoring services (Prometheus, Datadog)
- ❌ Real-time alerting system
- ❌ Historical time-series database
- ❌ User authentication/authorization metrics

---

## Architecture

### Components

```
┌─────────────────────────────────────────────────────────┐
│                   Middleware Layer                      │
│  - Request/Response tracking                            │
│  - Automatic error capture                              │
│  - Latency measurement                                  │
└─────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────┐
│                   Metrics Service                       │
│  - Collect metrics from all sources                     │
│  - Store in-memory counters + database                  │
│  - Aggregate and compute statistics                     │
└─────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────┐
│                   Metrics API                           │
│  GET /metrics/summary - Overall system metrics          │
│  GET /metrics/embeddings - Embedding stats              │
│  GET /metrics/search - Search performance               │
│  GET /metrics/errors - Error tracking                   │
│  GET /metrics/costs - API cost tracking                 │
└─────────────────────────────────────────────────────────┘
```

### Data Storage Strategy

**In-Memory Metrics** (Fast, reset on restart):
- Request counters
- Active connections
- Recent latencies (ring buffer)
- Error rates (sliding window)

**Database Metrics** (Persistent, slower):
- Embedding generation events
- Search queries and results
- Error logs
- API usage history
- Cost tracking

**Rationale**: Hybrid approach balances performance with persistence.

---

## Database Schema

### New Tables

#### 1. `metric_events` Table
```sql
CREATE TABLE metric_events (
    id INTEGER PRIMARY KEY,
    event_type VARCHAR(50) NOT NULL,  -- 'embedding', 'search', 'error', 'api_call'
    event_name VARCHAR(100) NOT NULL, -- specific event name
    value FLOAT,                       -- numeric value (latency, count, etc.)
    metadata JSON,                     -- flexible additional data
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_event_type (event_type),
    INDEX idx_event_name (event_name),
    INDEX idx_created_at (created_at)
);
```

#### 2. `api_usage` Table
```sql
CREATE TABLE api_usage (
    id INTEGER PRIMARY KEY,
    service VARCHAR(50) NOT NULL,     -- 'openai', 'hf'
    endpoint VARCHAR(100),             -- specific API endpoint
    tokens_used INTEGER,               -- for OpenAI
    cost_usd DECIMAL(10, 6),          -- estimated cost
    request_metadata JSON,             -- request details
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_service (service),
    INDEX idx_created_at (created_at)
);
```

#### 3. `error_logs` Table
```sql
CREATE TABLE error_logs (
    id INTEGER PRIMARY KEY,
    endpoint VARCHAR(200),             -- API endpoint where error occurred
    error_type VARCHAR(100),           -- exception class name
    error_message TEXT,                -- error message
    stack_trace TEXT,                  -- full traceback
    request_data JSON,                 -- sanitized request data
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_endpoint (endpoint),
    INDEX idx_error_type (error_type),
    INDEX idx_created_at (created_at)
);
```

---

## Implementation Plan (TDD)

### Step 1: Database Schema (Day 1 Morning)

**RED Phase:**
- Write migration tests (`test_add_metrics_tables.py`)
- Test table creation
- Test indexes exist
- Test constraints

**GREEN Phase:**
- Create Alembic migration
- Add SQLAlchemy models: `MetricEvent`, `ApiUsage`, `ErrorLog`

**Tests**: ~8 tests

---

### Step 2: Metrics Service (Day 1 Afternoon)

**RED Phase:**
- Write service tests (`test_metrics_service.py`)
  - Test metric event recording
  - Test counter increments
  - Test latency tracking
  - Test aggregation functions
  - Test cost calculation

**GREEN Phase:**
- Create `services/metrics_service.py`
- Implement `MetricsService` class:
  - `record_event(event_type, event_name, value, metadata)`
  - `increment_counter(counter_name)`
  - `record_latency(operation, duration_ms)`
  - `record_error(endpoint, error_type, error_msg, stack_trace)`
  - `record_api_usage(service, endpoint, tokens, cost)`
  - `get_summary()` - Overall metrics
  - `get_embedding_metrics()` - Embedding stats
  - `get_search_metrics()` - Search stats
  - `get_error_metrics()` - Error rates
  - `get_cost_metrics()` - API costs

**Tests**: ~15 tests

---

### Step 3: Metrics Middleware (Day 2 Morning)

**RED Phase:**
- Write middleware tests (`test_metrics_middleware.py`)
  - Test request counting
  - Test latency tracking
  - Test error capture
  - Test endpoint grouping
  - Test 4xx vs 5xx classification

**GREEN Phase:**
- Create `middleware/metrics_middleware.py`
- Implement `MetricsMiddleware`:
  - Capture request start time
  - Increment request counter
  - Track response status codes
  - Record latency
  - Capture errors

**Tests**: ~10 tests

---

### Step 4: Instrumentation (Day 2 Afternoon)

**Instrument Existing Services:**

1. **Embedding Service** (`services/embedding_service.py`):
   ```python
   def embed_text(text: str) -> List[float]:
       start = time.time()
       try:
           embedding = # ... generate embedding

           # Record success metric
           metrics_service.record_event(
               event_type="embedding",
               event_name="text_embedded",
               value=time.time() - start,
               metadata={"text_length": len(text), "pii_detected": detect_pii(text)}
           )

           return embedding
       except Exception as e:
           # Record failure metric
           metrics_service.record_event(
               event_type="embedding",
               event_name="embedding_failed",
               metadata={"error": str(e)}
           )
           raise
   ```

2. **Vector Search** (`services/vector_search.py`):
   ```python
   def search_by_text(db, query_text, limit, threshold, search_type):
       start = time.time()

       results = # ... perform search

       metrics_service.record_event(
           event_type="search",
           event_name="search_executed",
           value=time.time() - start,
           metadata={
               "search_type": search_type,
               "results_count": len(results),
               "threshold": threshold,
               "query_length": len(query_text)
           }
       )

       return results
   ```

3. **Summarization Service** (`summarization.py`):
   ```python
   def generate_summary(text: str) -> str:
       response = openai.chat.completions.create(...)

       # Record API usage
       tokens_used = response.usage.total_tokens
       cost = calculate_cost(tokens_used, model)

       metrics_service.record_api_usage(
           service="openai",
           endpoint=f"chat/{model}",
           tokens=tokens_used,
           cost=cost
       )

       return response.choices[0].message.content
   ```

**Tests**: ~12 integration tests

---

### Step 5: Metrics API (Day 3 Morning)

**RED Phase:**
- Write API tests (`test_metrics_api.py`)
  - Test GET /metrics/summary
  - Test GET /metrics/embeddings
  - Test GET /metrics/search
  - Test GET /metrics/errors
  - Test GET /metrics/costs
  - Test date range filtering
  - Test response schemas

**GREEN Phase:**
- Create `routers/metrics.py`
- Create response schemas in `schemas.py`:
  - `MetricsSummary`
  - `EmbeddingMetrics`
  - `SearchMetrics`
  - `ErrorMetrics`
  - `CostMetrics`
- Implement endpoints with proper Pydantic validation

**Tests**: ~15 tests

---

### Step 6: Documentation & Polish (Day 3 Afternoon)

- Update CLAUDE.md with metrics endpoints
- Add metrics section to README
- Document metric types and meanings
- Add example queries

---

## Metrics Specification

### 1. Summary Metrics (`GET /metrics/summary`)

```json
{
  "uptime_seconds": 3600,
  "total_requests": 1523,
  "requests_per_second": 0.42,
  "average_latency_ms": 145.3,
  "error_rate": 0.023,
  "embeddings_generated": 458,
  "searches_performed": 234,
  "total_api_cost_usd": 2.45
}
```

### 2. Embedding Metrics (`GET /metrics/embeddings`)

```json
{
  "total_embeddings": 458,
  "conversation_embeddings": 29,
  "segment_embeddings": 429,
  "average_generation_time_ms": 52.3,
  "pii_detections": 12,
  "failures": 2,
  "success_rate": 0.996,
  "embeddings_per_hour": 127.2
}
```

### 3. Search Metrics (`GET /metrics/search`)

```json
{
  "total_searches": 234,
  "conversation_searches": 156,
  "segment_searches": 78,
  "average_latency_ms": 89.5,
  "p95_latency_ms": 243.1,
  "p99_latency_ms": 456.7,
  "average_results": 8.3,
  "searches_with_no_results": 23,
  "searches_per_hour": 65.0
}
```

### 4. Error Metrics (`GET /metrics/errors`)

```json
{
  "total_errors": 35,
  "error_rate": 0.023,
  "errors_by_type": {
    "HTTPException": 20,
    "TranscriptionError": 10,
    "DatabaseError": 5
  },
  "errors_by_endpoint": {
    "/conversations/upload_audio": 15,
    "/search": 10,
    "/conversations/{id}/summarize": 10
  },
  "4xx_errors": 20,
  "5xx_errors": 15
}
```

### 5. Cost Metrics (`GET /metrics/costs`)

```json
{
  "total_cost_usd": 2.45,
  "costs_by_service": {
    "openai": {
      "total_cost_usd": 2.45,
      "total_tokens": 125000,
      "requests": 87
    }
  },
  "costs_by_operation": {
    "summarization": 1.80,
    "title_generation": 0.65
  },
  "estimated_monthly_cost_usd": 73.50
}
```

---

## Query Parameters

All metrics endpoints support:
- `since`: ISO timestamp (default: application start)
- `until`: ISO timestamp (default: now)
- `granularity`: "hour", "day", "week" (for time-series data)

Example:
```bash
GET /metrics/embeddings?since=2025-11-01T00:00:00&until=2025-11-16T23:59:59
```

---

## Cost Calculation

### OpenAI Pricing (as of 2025-11)

```python
MODEL_PRICING = {
    "gpt-3.5-turbo": {
        "input": 0.0015 / 1000,   # per token
        "output": 0.002 / 1000,
    },
    "gpt-4": {
        "input": 0.03 / 1000,
        "output": 0.06 / 1000,
    },
    "o1": {
        "input": 0.015 / 1000,
        "output": 0.060 / 1000,
    }
}

def calculate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Calculate OpenAI API cost in USD."""
    pricing = MODEL_PRICING.get(model, MODEL_PRICING["gpt-3.5-turbo"])

    input_cost = input_tokens * pricing["input"]
    output_cost = output_tokens * pricing["output"]

    return input_cost + output_cost
```

---

## Testing Strategy

### Unit Tests (~40 tests total)

1. **Migration Tests** (8 tests)
   - Table creation
   - Index creation
   - Constraints
   - Rollback

2. **Service Tests** (15 tests)
   - Event recording
   - Counter operations
   - Aggregations
   - Cost calculations
   - Error handling

3. **Middleware Tests** (10 tests)
   - Request tracking
   - Latency measurement
   - Error capture
   - Status code handling

4. **API Tests** (15 tests)
   - All endpoints
   - Query parameters
   - Response schemas
   - Date filtering

### Integration Tests (~12 tests)

1. **Instrumentation Tests**
   - Embedding metrics captured
   - Search metrics captured
   - API usage tracked
   - Errors logged

---

## Performance Considerations

### In-Memory Metrics
- Use thread-safe counters (`threading.Lock`)
- Ring buffers for recent latencies (max 1000 entries)
- Periodic flush to database (every 60 seconds)

### Database Metrics
- Batch insert for high-volume events
- Async writes (don't block requests)
- Retention policy: Keep 30 days, archive older

### Query Optimization
- Pre-aggregate common queries
- Cache summary metrics (1-minute TTL)
- Use database indexes effectively

---

## Security Considerations

### Data Sanitization
- Remove PII from error logs
- Sanitize request data before storing
- Don't log sensitive headers (Authorization, API keys)

### Access Control
- Metrics endpoints require authentication (future Phase 9)
- For now: Only accessible from localhost

### Cost Protection
- Monitor API usage patterns
- Alert on unusual spikes
- Rate limiting on expensive operations

---

## Success Criteria

Phase 8 is complete when:
- ✅ All 52 tests pass (40 unit + 12 integration)
- ✅ No regressions in existing tests (275 tests still passing)
- ✅ All 5 metrics endpoints working
- ✅ Instrumentation added to all critical paths
- ✅ Documentation updated
- ✅ Cost tracking accurate within 5%
- ✅ Metrics survive server restart (database persistence)

---

## Future Enhancements (Post-Phase 8)

- Export metrics to Prometheus format
- Real-time dashboards (Grafana)
- Alerting system (threshold-based)
- Anomaly detection (ML-based)
- User-level metrics (requires auth)
- A/B testing framework

---

## Files to Create

1. **Database:**
   - `migrations/versions/XXXXX_add_metrics_tables.py`

2. **Models:**
   - Update `models.py`: Add `MetricEvent`, `ApiUsage`, `ErrorLog`

3. **Services:**
   - `services/metrics_service.py` (~400 lines)

4. **Middleware:**
   - `middleware/metrics_middleware.py` (~150 lines)

5. **Routers:**
   - `routers/metrics.py` (~250 lines)

6. **Schemas:**
   - Update `schemas.py`: Add metrics response schemas (~200 lines)

7. **Tests:**
   - `tests/test_migrations/test_add_metrics_tables.py` (~200 lines)
   - `tests/test_services/test_metrics_service.py` (~500 lines)
   - `tests/test_middleware/test_metrics_middleware.py` (~350 lines)
   - `tests/test_integration/test_metrics_api.py` (~550 lines)
   - `tests/test_integration/test_metrics_instrumentation.py` (~400 lines)

8. **Documentation:**
   - Update `CLAUDE.md`
   - Update `backend/README.md` (if exists)

---

## Total Estimated Lines of Code

- **Production Code:** ~1,000 lines
- **Test Code:** ~2,000 lines
- **Documentation:** ~500 lines
- **Total:** ~3,500 lines

---

**Next Step:** Begin RED phase with migration tests.
