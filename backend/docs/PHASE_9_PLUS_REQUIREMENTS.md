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

## Phase 14: Advanced HybridRAG Features

### 14.1 Advanced Ranking Algorithms

**Requirement**: Improve search result quality with sophisticated ranking.

**Current Behavior**: Simple cosine similarity ranking only.

**Desired Features**:

#### Reciprocal Rank Fusion (RRF)
Combine multiple search strategies (semantic + keyword + metadata) with weighted fusion.

```python
def reciprocal_rank_fusion(
    semantic_results: List[Result],
    keyword_results: List[Result],
    metadata_results: List[Result],
    weights: dict = {"semantic": 0.6, "keyword": 0.3, "metadata": 0.1}
) -> List[Result]:
    """
    Fuse multiple ranking lists using RRF algorithm.

    RRF Score = Σ(weight_i / (k + rank_i))
    where k=60 (standard constant)
    """
    k = 60
    scores = defaultdict(float)

    for result, rank in enumerate(semantic_results):
        scores[result.id] += weights["semantic"] / (k + rank)

    for result, rank in enumerate(keyword_results):
        scores[result.id] += weights["keyword"] / (k + rank)

    for result, rank in enumerate(metadata_results):
        scores[result.id] += weights["metadata"] / (k + rank)

    return sorted(scores.items(), key=lambda x: x[1], reverse=True)
```

#### BM25 Keyword Ranking
Add BM25 (Best Matching 25) for keyword-based retrieval alongside semantic search.

```python
from rank_bm25 import BM25Okapi

class HybridSearchEngine:
    def __init__(self):
        self.bm25_index = None
        self.semantic_index = None  # Existing FAISS/vector index

    def build_bm25_index(self, documents: List[str]):
        """Build BM25 index for keyword search."""
        tokenized_docs = [doc.lower().split() for doc in documents]
        self.bm25_index = BM25Okapi(tokenized_docs)

    def hybrid_search(self, query: str, limit: int = 10):
        """Combine semantic and keyword search."""
        # Semantic search
        semantic_results = self.semantic_search(query, limit=50)

        # Keyword search (BM25)
        keyword_results = self.bm25_index.get_top_n(
            query.lower().split(),
            self.documents,
            n=50
        )

        # Fuse results
        return reciprocal_rank_fusion(semantic_results, keyword_results)
```

#### Query Expansion
Improve recall with automatic query expansion using synonyms and related terms.

```python
from sentence_transformers import util

def expand_query(query: str, expansion_count: int = 3) -> List[str]:
    """
    Expand query with semantically similar terms.

    Uses:
    - WordNet synonyms
    - Semantic similarity from embedding model
    - Domain-specific thesaurus
    """
    expanded_queries = [query]

    # Get embedding for original query
    query_embedding = embedding_model.encode(query)

    # Find similar terms in corpus
    corpus_embeddings = load_corpus_embeddings()
    similarities = util.cos_sim(query_embedding, corpus_embeddings)
    top_similar = torch.topk(similarities, k=expansion_count)

    for idx in top_similar.indices[0]:
        expanded_queries.append(corpus_terms[idx])

    return expanded_queries
```

**Implementation Estimate**: 1-2 weeks

---

### 14.2 Multi-Level Caching

**Requirement**: Improve search performance with intelligent caching.

**Current Behavior**: No caching, every search hits database and embedding model.

**Desired Architecture**:

```
┌─────────────────────────────────────────────┐
│              L1: Query Cache                │
│  LRU cache for exact query matches          │
│  Size: 1000 queries, TTL: 5 minutes         │
└─────────────────────────────────────────────┘
                    ↓ (miss)
┌─────────────────────────────────────────────┐
│         L2: Embedding Cache                 │
│  Cache query embeddings                      │
│  Size: 10,000 embeddings, TTL: 1 hour       │
└─────────────────────────────────────────────┘
                    ↓ (miss)
┌─────────────────────────────────────────────┐
│         L3: Result Cache                    │
│  Cache search results by embedding hash     │
│  Size: 5,000 results, TTL: 15 minutes       │
└─────────────────────────────────────────────┘
```

**Implementation**:

```python
from functools import lru_cache
import hashlib
from datetime import datetime, timedelta

class MultiLevelCache:
    def __init__(self):
        self.query_cache = {}  # L1: exact queries
        self.embedding_cache = {}  # L2: query embeddings
        self.result_cache = {}  # L3: search results

        # TTLs
        self.query_ttl = timedelta(minutes=5)
        self.embedding_ttl = timedelta(hours=1)
        self.result_ttl = timedelta(minutes=15)

    def get_cached_results(self, query: str, threshold: float) -> Optional[List]:
        """L1: Check for exact query match."""
        cache_key = f"{query}:{threshold}"

        if cache_key in self.query_cache:
            cached, timestamp = self.query_cache[cache_key]
            if datetime.now() - timestamp < self.query_ttl:
                return cached

        return None

    def get_cached_embedding(self, query: str) -> Optional[np.ndarray]:
        """L2: Check for cached query embedding."""
        if query in self.embedding_cache:
            embedding, timestamp = self.embedding_cache[query]
            if datetime.now() - timestamp < self.embedding_ttl:
                return embedding

        return None

    def cache_results(self, query: str, threshold: float, results: List):
        """Store results in L1 cache."""
        cache_key = f"{query}:{threshold}"
        self.query_cache[cache_key] = (results, datetime.now())

        # Evict oldest if cache too large
        if len(self.query_cache) > 1000:
            oldest_key = min(
                self.query_cache.keys(),
                key=lambda k: self.query_cache[k][1]
            )
            del self.query_cache[oldest_key]
```

**Cache Invalidation Strategy**:
- **On conversation update**: Invalidate L1/L3 caches
- **On new embedding**: Invalidate L2/L3 caches for affected conversations
- **On schema change**: Clear all caches

**Performance Impact**:
- **L1 hit**: 0.1ms (99% faster)
- **L2 hit**: 50ms (50% faster, skip embedding generation)
- **L3 hit**: 80ms (20% faster, skip vector search)

**Implementation Estimate**: 1 week

---

### 14.3 Semantic Reranking

**Requirement**: Improve top-K results with cross-encoder reranking.

**Current Behavior**: Returns top-K from single-vector similarity.

**Desired Behavior**: Use two-stage retrieval:
1. **Stage 1 (Fast)**: Retrieve top-100 candidates with bi-encoder (current system)
2. **Stage 2 (Accurate)**: Rerank top-100 with cross-encoder for final top-10

**Implementation**:

```python
from sentence_transformers import CrossEncoder

class RerankedSearch:
    def __init__(self):
        # Stage 1: Fast bi-encoder (existing)
        self.bi_encoder = SentenceTransformer('all-MiniLM-L6-v2')

        # Stage 2: Accurate cross-encoder
        self.cross_encoder = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')

    def search_with_reranking(
        self,
        query: str,
        limit: int = 10,
        candidate_pool: int = 100
    ) -> List[Result]:
        """Two-stage retrieval with reranking."""

        # Stage 1: Fast retrieval of candidates
        candidates = self.vector_search(
            query,
            limit=candidate_pool,
            threshold=0.3  # Lower threshold for recall
        )

        # Stage 2: Rerank with cross-encoder
        query_doc_pairs = [(query, doc.text) for doc in candidates]
        rerank_scores = self.cross_encoder.predict(query_doc_pairs)

        # Combine with original scores
        for doc, rerank_score in zip(candidates, rerank_scores):
            doc.final_score = 0.7 * doc.similarity + 0.3 * rerank_score

        # Return top-K reranked
        return sorted(candidates, key=lambda x: x.final_score, reverse=True)[:limit]
```

**Performance Considerations**:
- Cross-encoder is 10x slower than bi-encoder
- Only run on top-100 candidates (acceptable latency: ~200ms)
- Cache cross-encoder results for common query-document pairs

**Accuracy Improvement**: +15-25% on relevance metrics (nDCG@10)

**Implementation Estimate**: 3-5 days

---

## Phase 15: Observability Dashboard & Visualization

### 15.1 Frontend Metrics Dashboard

**Requirement**: Real-time visualization of system metrics for monitoring and debugging.

**Technology Stack**:
- **Frontend**: React + Chart.js / Recharts
- **Backend**: Existing `/metrics/*` endpoints (Phase 8)
- **Real-time**: WebSocket or Server-Sent Events (SSE) for live updates

**Dashboard Sections**:

#### 1. Overview Panel
```typescript
interface OverviewMetrics {
  uptime: string;
  totalRequests: number;
  requestsPerSecond: number;
  averageLatency: number;
  errorRate: number;
  totalCost: number;
}

// Component
const OverviewPanel: React.FC = () => {
  const [metrics, setMetrics] = useState<OverviewMetrics>();

  useEffect(() => {
    // Poll every 5 seconds
    const interval = setInterval(async () => {
      const data = await fetch('/metrics/summary').then(r => r.json());
      setMetrics(data);
    }, 5000);

    return () => clearInterval(interval);
  }, []);

  return (
    <Grid container spacing={2}>
      <MetricCard title="Uptime" value={metrics?.uptime} />
      <MetricCard title="Requests/sec" value={metrics?.requestsPerSecond} />
      <MetricCard title="Avg Latency" value={`${metrics?.averageLatency}ms`} />
      <MetricCard title="Error Rate" value={`${(metrics?.errorRate * 100).toFixed(2)}%`} />
    </Grid>
  );
};
```

#### 2. Cost Analytics
```typescript
const CostAnalytics: React.FC = () => {
  return (
    <>
      {/* Pie chart: Cost by service (OpenAI, HF, etc.) */}
      <PieChart data={costsByService} />

      {/* Line chart: Cost over time (last 7 days) */}
      <LineChart data={costsTimeSeries} />

      {/* Table: Top 10 expensive operations */}
      <CostTable data={expensiveOperations} />

      {/* Alert: Cost threshold warnings */}
      {monthlyCost > threshold && <Alert severity="warning">...</Alert>}
    </>
  );
};
```

#### 3. Search Performance
```typescript
const SearchPerformance: React.FC = () => {
  return (
    <>
      {/* Histogram: Search latency distribution */}
      <HistogramChart data={searchLatencies} />

      {/* Line chart: Search volume over time */}
      <LineChart data={searchVolume} />

      {/* Table: Slow queries (p99 latency) */}
      <SlowQueriesTable data={slowQueries} />
    </>
  );
};
```

#### 4. Error Dashboard
```typescript
const ErrorDashboard: React.FC = () => {
  return (
    <>
      {/* Bar chart: Errors by type */}
      <BarChart data={errorsByType} />

      {/* Timeline: Recent errors */}
      <ErrorTimeline errors={recentErrors} />

      {/* Detail modal: Stack traces */}
      <ErrorDetailModal error={selectedError} />
    </>
  );
};
```

**Real-time Updates with SSE**:

```typescript
// Backend endpoint
@router.get("/metrics/stream")
async def stream_metrics():
    async def event_generator():
        while True:
            metrics = get_current_metrics()
            yield f"data: {json.dumps(metrics)}\n\n"
            await asyncio.sleep(1)

    return EventSourceResponse(event_generator())

// Frontend consumer
const useMetricsStream = () => {
  const [metrics, setMetrics] = useState<Metrics>();

  useEffect(() => {
    const eventSource = new EventSource('/metrics/stream');

    eventSource.onmessage = (event) => {
      const data = JSON.parse(event.data);
      setMetrics(data);
    };

    return () => eventSource.close();
  }, []);

  return metrics;
};
```

**Implementation Estimate**: 2-3 weeks

---

### 15.2 Prometheus/Grafana Integration

**Requirement**: Export metrics in Prometheus format for enterprise monitoring.

**Why Prometheus/Grafana**:
- Industry standard for monitoring
- Advanced alerting capabilities
- Long-term metric storage (years)
- Beautiful pre-built dashboards
- Integration with incident management (PagerDuty, etc.)

**Architecture**:

```
┌────────────────┐
│  FastAPI App   │
│  (metrics)     │
└───────┬────────┘
        │ Scrape every 15s
        ↓
┌────────────────┐      ┌──────────────┐
│  Prometheus    │ ───→ │   Grafana    │
│  (storage)     │      │ (viz + alert)│
└────────────────┘      └──────────────┘
        │
        ↓
┌────────────────┐
│  Alertmanager  │
│  (notifications)│
└────────────────┘
```

**Implementation**:

```python
# backend/routers/prometheus.py
from prometheus_client import (
    Counter, Histogram, Gauge, generate_latest,
    CONTENT_TYPE_LATEST, REGISTRY
)
from fastapi import Response

# Define metrics
request_count = Counter(
    'transcriber_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status']
)

request_latency = Histogram(
    'transcriber_request_latency_seconds',
    'Request latency in seconds',
    ['endpoint']
)

active_conversations = Gauge(
    'transcriber_active_conversations',
    'Number of conversations in database'
)

openai_api_calls = Counter(
    'transcriber_openai_calls_total',
    'Total OpenAI API calls',
    ['model', 'operation']
)

openai_cost = Counter(
    'transcriber_openai_cost_usd',
    'Total OpenAI cost in USD',
    ['model']
)

@router.get("/metrics/prometheus")
def prometheus_metrics():
    """Export metrics in Prometheus format."""
    # Update gauges from database
    db = SessionLocal()
    active_conversations.set(db.query(Conversation).count())
    db.close()

    # Generate Prometheus text format
    return Response(
        content=generate_latest(REGISTRY),
        media_type=CONTENT_TYPE_LATEST
    )
```

**Prometheus Configuration** (`prometheus.yml`):

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: 'transcriber'
    static_configs:
      - targets: ['localhost:8000']
    metrics_path: '/metrics/prometheus'
```

**Grafana Dashboard Template**:

```json
{
  "dashboard": {
    "title": "Transcriber Monitoring",
    "panels": [
      {
        "title": "Request Rate",
        "targets": [{
          "expr": "rate(transcriber_requests_total[5m])"
        }]
      },
      {
        "title": "P99 Latency",
        "targets": [{
          "expr": "histogram_quantile(0.99, transcriber_request_latency_seconds)"
        }]
      },
      {
        "title": "OpenAI Cost (24h)",
        "targets": [{
          "expr": "increase(transcriber_openai_cost_usd[24h])"
        }]
      }
    ]
  }
}
```

**Implementation Estimate**: 1 week

---

### 15.3 Real-Time Alerting System

**Requirement**: Proactive notifications for critical issues.

**Alert Types**:

#### 1. Error Rate Alerts
```yaml
# Prometheus AlertManager rule
groups:
  - name: transcriber_alerts
    rules:
      - alert: HighErrorRate
        expr: rate(transcriber_requests_total{status=~"5.."}[5m]) > 0.05
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "High error rate detected"
          description: "Error rate is {{ $value }} (threshold: 5%)"
```

#### 2. Cost Threshold Alerts
```python
# Backend implementation
from backend.services.alert_service import AlertService

async def check_cost_threshold():
    """Background task to check daily costs."""
    alert_service = AlertService()

    daily_cost = get_daily_cost()
    monthly_projection = daily_cost * 30

    if monthly_projection > COST_THRESHOLD:
        alert_service.send_alert(
            severity="warning",
            title="Cost Threshold Exceeded",
            message=f"Projected monthly cost: ${monthly_projection:.2f}",
            channels=["email", "slack"]
        )
```

#### 3. Performance Degradation Alerts
```python
async def monitor_search_performance():
    """Alert on search latency degradation."""
    p95_latency = get_p95_search_latency(window="5m")
    baseline = get_baseline_latency()

    if p95_latency > baseline * 2:  # 100% increase
        alert_service.send_alert(
            severity="warning",
            title="Search Performance Degradation",
            message=f"P95 latency: {p95_latency}ms (baseline: {baseline}ms)"
        )
```

#### 4. Data Quality Alerts
```python
async def monitor_embedding_quality():
    """Alert on unusually low embedding quality."""
    recent_embeddings = get_recent_embeddings(limit=100)
    avg_norm = np.mean([np.linalg.norm(e) for e in recent_embeddings])

    # Embeddings should have norm ~1 for normalized vectors
    if avg_norm < 0.5 or avg_norm > 1.5:
        alert_service.send_alert(
            severity="critical",
            title="Embedding Quality Issue",
            message=f"Average embedding norm: {avg_norm} (expected: ~1.0)"
        )
```

**Notification Channels**:

```python
class AlertService:
    def send_alert(
        self,
        severity: str,
        title: str,
        message: str,
        channels: List[str] = ["email"]
    ):
        """Send alert via configured channels."""
        for channel in channels:
            if channel == "email":
                self.send_email_alert(severity, title, message)
            elif channel == "slack":
                self.send_slack_alert(severity, title, message)
            elif channel == "webhook":
                self.send_webhook_alert(severity, title, message)

    def send_slack_alert(self, severity: str, title: str, message: str):
        """Send alert to Slack channel."""
        slack_client.chat_postMessage(
            channel="#transcriber-alerts",
            attachments=[{
                "color": "danger" if severity == "critical" else "warning",
                "title": title,
                "text": message,
                "footer": "Transcriber Monitoring",
                "ts": time.time()
            }]
        )
```

**Implementation Estimate**: 1 week

---

## Phase 16: Advanced Analytics & ML Features

### 16.1 Anomaly Detection (ML-Based)

**Requirement**: Automatically detect unusual patterns in metrics.

**Use Cases**:
- Detect unusual search patterns (possible attack)
- Identify degrading search quality
- Spot cost anomalies
- Predict system failures

**Implementation** (using Isolation Forest):

```python
from sklearn.ensemble import IsolationForest
import numpy as np

class AnomalyDetector:
    def __init__(self):
        self.model = IsolationForest(contamination=0.1, random_state=42)
        self.is_trained = False

    def train(self, historical_metrics: List[dict]):
        """Train on historical normal behavior."""
        features = self.extract_features(historical_metrics)
        self.model.fit(features)
        self.is_trained = True

    def extract_features(self, metrics: List[dict]) -> np.ndarray:
        """Extract feature vector from metrics."""
        return np.array([
            [
                m['request_rate'],
                m['average_latency'],
                m['error_rate'],
                m['search_volume'],
                m['cost_per_request']
            ]
            for m in metrics
        ])

    def detect_anomalies(self, current_metrics: dict) -> bool:
        """Detect if current metrics are anomalous."""
        if not self.is_trained:
            return False

        features = self.extract_features([current_metrics])
        prediction = self.model.predict(features)

        # -1 = anomaly, 1 = normal
        return prediction[0] == -1

# Background task
async def monitor_for_anomalies():
    detector = AnomalyDetector()

    # Train on last 7 days
    historical = get_metrics_history(days=7)
    detector.train(historical)

    # Check current metrics
    while True:
        current = get_current_metrics()

        if detector.detect_anomalies(current):
            alert_service.send_alert(
                severity="warning",
                title="Anomaly Detected",
                message=f"Unusual metrics pattern detected: {current}"
            )

        await asyncio.sleep(60)
```

**Implementation Estimate**: 1-2 weeks

---

### 16.2 User-Level Metrics (Requires Authentication)

**Requirement**: Track metrics per user for multi-tenant system.

**Prerequisites**: Authentication system (OAuth2, JWT)

**Features**:
- Per-user API quota tracking
- Per-user cost attribution
- Per-user search patterns
- Per-user conversation statistics

**Implementation**:

```python
# Add user_id to all metric events
class MetricsService:
    def record_event(
        self,
        event_type: str,
        event_name: str,
        user_id: Optional[str] = None,  # NEW
        **kwargs
    ):
        event = MetricEvent(
            event_type=event_type,
            event_name=event_name,
            user_id=user_id,  # NEW column
            **kwargs
        )
        self.db.add(event)

# Query per-user metrics
@router.get("/metrics/users/{user_id}")
def get_user_metrics(user_id: str, db: Session = Depends(get_db)):
    """Get metrics for specific user."""
    metrics_service = MetricsService(db)

    return {
        "user_id": user_id,
        "total_requests": metrics_service.count_user_requests(user_id),
        "total_cost": metrics_service.calculate_user_cost(user_id),
        "quota_used": metrics_service.get_quota_usage(user_id),
        "quota_limit": get_user_quota(user_id)
    }
```

**Implementation Estimate**: 3-5 days (assuming auth already exists)

---

### 16.3 A/B Testing Framework

**Requirement**: Test different ranking algorithms, models, or features.

**Features**:
- Split traffic between variants
- Track conversion metrics
- Statistical significance testing
- Automatic winner selection

**Implementation**:

```python
from enum import Enum
import random

class ExperimentVariant(Enum):
    CONTROL = "control"
    TREATMENT_A = "treatment_a"
    TREATMENT_B = "treatment_b"

class ABTestFramework:
    def __init__(self):
        self.experiments = {}

    def create_experiment(
        self,
        experiment_id: str,
        variants: List[ExperimentVariant],
        traffic_split: dict = None
    ):
        """
        Create new A/B test.

        Example:
            create_experiment(
                "search_ranking_v2",
                variants=[CONTROL, TREATMENT_A],
                traffic_split={"control": 0.5, "treatment_a": 0.5}
            )
        """
        if traffic_split is None:
            # Equal split
            split_value = 1.0 / len(variants)
            traffic_split = {v.value: split_value for v in variants}

        self.experiments[experiment_id] = {
            "variants": variants,
            "traffic_split": traffic_split,
            "active": True
        }

    def assign_variant(
        self,
        experiment_id: str,
        user_id: str
    ) -> ExperimentVariant:
        """Deterministic variant assignment based on user_id."""
        experiment = self.experiments[experiment_id]

        # Hash user_id for consistent assignment
        hash_value = int(hashlib.md5(user_id.encode()).hexdigest(), 16)
        random.seed(hash_value)

        # Weighted random choice
        return random.choices(
            experiment["variants"],
            weights=[
                experiment["traffic_split"][v.value]
                for v in experiment["variants"]
            ]
        )[0]

    def record_conversion(
        self,
        experiment_id: str,
        user_id: str,
        variant: ExperimentVariant,
        metric_name: str,
        metric_value: float
    ):
        """Record conversion metric for analysis."""
        db = SessionLocal()
        db.add(ExperimentMetric(
            experiment_id=experiment_id,
            user_id=user_id,
            variant=variant.value,
            metric_name=metric_name,
            metric_value=metric_value,
            created_at=datetime.now()
        ))
        db.commit()

# Usage in search endpoint
@router.get("/search")
def search(
    query: str,
    user_id: str = Depends(get_current_user)
):
    ab_test = ABTestFramework()

    # Assign to variant
    variant = ab_test.assign_variant("ranking_algorithm_test", user_id)

    # Use different ranking based on variant
    if variant == ExperimentVariant.CONTROL:
        results = standard_ranking(query)
    elif variant == ExperimentVariant.TREATMENT_A:
        results = new_ranking_algorithm(query)

    # Record metrics
    ab_test.record_conversion(
        "ranking_algorithm_test",
        user_id,
        variant,
        "search_latency",
        latency_ms
    )

    return results
```

**Statistical Analysis**:

```python
from scipy import stats

def analyze_experiment(experiment_id: str, metric_name: str):
    """Run statistical significance test."""
    db = SessionLocal()

    # Get metrics for each variant
    control_metrics = db.query(ExperimentMetric).filter(
        ExperimentMetric.experiment_id == experiment_id,
        ExperimentMetric.variant == "control",
        ExperimentMetric.metric_name == metric_name
    ).all()

    treatment_metrics = db.query(ExperimentMetric).filter(
        ExperimentMetric.experiment_id == experiment_id,
        ExperimentMetric.variant == "treatment_a",
        ExperimentMetric.metric_name == metric_name
    ).all()

    # T-test
    control_values = [m.metric_value for m in control_metrics]
    treatment_values = [m.metric_value for m in treatment_metrics]

    t_stat, p_value = stats.ttest_ind(control_values, treatment_values)

    return {
        "experiment_id": experiment_id,
        "metric": metric_name,
        "control_mean": np.mean(control_values),
        "treatment_mean": np.mean(treatment_values),
        "p_value": p_value,
        "significant": p_value < 0.05,
        "winner": "treatment" if np.mean(treatment_values) > np.mean(control_values) else "control"
    }
```

**Implementation Estimate**: 2 weeks

---

## Updated Implementation Priority

### Critical Path (Phases 9-10)
1. **Phase 9**: Error handling, validation, security (2-3 weeks)
2. **Phase 10**: Resilience, buffering, DoS protection (1-2 weeks)

### Feature Enhancements (Phases 14-15)
3. **Phase 14**: Advanced HybridRAG (ranking, caching, reranking) (3-4 weeks)
4. **Phase 15**: Observability dashboard + Prometheus (3-4 weeks)

### Advanced Features (Phase 16)
5. **Phase 16**: ML-based anomaly detection, A/B testing (2-3 weeks)

### Foundation & Cleanup (Phases 11-13)
6. **Phase 11**: Cost validation edge cases (3-5 days)
7. **Phase 12**: Test infrastructure fixes (2-3 days)
8. **Phase 13**: Health check consolidation (TBD)

---

## Updated Estimated Effort

**Critical (Phases 9-10)**: 3-5 weeks
**Enhancements (Phases 14-15)**: 6-8 weeks
**Advanced (Phase 16)**: 2-3 weeks
**Cleanup (Phases 11-13)**: 1-2 weeks

**Total**: 12-18 weeks (~3-4 months) for complete implementation

---

## Technology Stack Summary

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Ranking | BM25 + RRF | Hybrid keyword + semantic search |
| Reranking | Cross-encoder | Improve top-K accuracy |
| Caching | Multi-level LRU | Performance optimization |
| Frontend Dashboard | React + Chart.js | Metrics visualization |
| Monitoring | Prometheus + Grafana | Enterprise-grade observability |
| Alerting | Prometheus Alertmanager | Real-time notifications |
| Anomaly Detection | Isolation Forest (scikit-learn) | ML-based pattern detection |
| A/B Testing | Custom framework | Experiment management |

---

**Next Steps**: Review and prioritize requirements with user before starting Phase 9.
