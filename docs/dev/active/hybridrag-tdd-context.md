# HybridRAG TDD Migration - Master Context Document

**Last Updated**: 2025-01-15 22:45 UTC
**Status**: ✅ PHASE 0 COMPLETE - Ready for Phase 1
**Implementation Status**: Pre-Phase 0 + Phase 0 COMPLETE (49 new tests, 198 total passing)
**Current Branch**: `feature/hybridrag-tdd`

---

## Executive Summary

This document captures the complete context of a comprehensive planning session for migrating the transcription application to HybridRAG architecture using strict Test-Driven Development (TDD) methodology. This was a planning and research session only - no implementation has begun.

**The next developer (or AI agent) picking up this work must read this entire document before proceeding.**

---

## Session Timeline & What Happened

### 1. Initial Request (User)
User presented a proposed HybridRAG architecture plan and asked for evaluation.

### 2. Research & Analysis (Claude)
I researched 2025 best practices for RAG systems and discovered:
- The original plan used outdated embedding models (bge-small-en-v1.5)
- Newer, more efficient models exist (Qwen3-Embedding-0.6B, BGE-M3)
- GraphRAG and multi-vector retrieval are now standard techniques
- OWASP Top 10 for LLMs 2025 is the new security standard

### 3. Revised Plan Created (Claude)
I created an improved architecture plan incorporating:
- Modern embedding models
- GraphRAG integration
- Multi-vector retrieval
- OWASP Top 10 for LLMs 2025 security
- Performance optimizations

### 4. Implementation Request (User)
User requested implementation using TDD methodology with CRITICAL requirements:
- **Feature flag `--new`** for dual-mode operation (legacy + HybridRAG coexist)
- **Data persistence VITAL** - zero data loss, idempotent migrations
- **100% feature parity** - existing features must work identically
- **TDD discipline** - write tests FIRST before any implementation code
- **Security paramount** - no compromises
- **Easy legacy removal** - structure code for clean deletion when ready

### 5. Clarifying Questions (Claude → User)
I asked detailed questions about:
- TDD approach preferences
- Test granularity levels
- Security concerns and threat models
- Dual-mode testing strategy
- Migration testing requirements
- Performance testing approach
- Test fixture strategies

### 6. User's Answers (CRITICAL - READ THESE)

**TDD Approach**: Hybrid methodology
- Phase 0: Write ALL regression tests upfront (foundation)
- Phase 1-8: Follow strict RED-GREEN-REFACTOR for each phase

**Test Granularity**: Multi-level testing
- Unit tests (service layer, utilities)
- Integration tests (workflows, cross-service)
- API contract tests (all 27 endpoints)

**Security Focus Areas**:
- Input validation (SQL injection, XSS, command injection)
- File upload security (type validation, size limits, path traversal)
- Data sanitization (before embedding, before LLM, in responses)
- AI-specific threats (prompt injection, PII leakage, excessive agency)

**Dual-Mode Testing**:
- Separate test suites for each mode
- Comparison tests to verify feature parity
- Both modes must pass all tests

**Migration Testing**:
- Schema validation (database structure correct)
- Data preservation (no data loss)
- Idempotency (can run migrations multiple times safely)

**Performance Testing**:
- Separate benchmark suite
- Establish baselines before changes
- Compare legacy vs HybridRAG performance

**Test Fixtures**:
- Hybrid approach (factories for complex scenarios, static for simple cases)

### 7. Security Research (Claude)
I researched OWASP Top 10 for LLMs 2025 and found:

**Critical Threats**:
- LLM01: Prompt Injection (92.78% success rate for multi-turn attacks without defenses)
- LLM02: Sensitive Information Disclosure
- LLM05: Improper Output Handling
- LLM06: Excessive Agency
- LLM10: Unbounded Consumption
- NEW: Vector/Embedding Weaknesses

**Attack Techniques**:
- Multi-turn jailbreak attacks
- Chain-of-thought hijacking
- Zero-click prompt injection (via embeddings)
- PII leakage through embeddings

**Defenses**:
- Content filtering (reduces attacks by 89.2%)
- Input/output sanitization
- Rate limiting
- PII detection and redaction
- Embedding security measures

### 8. Final Plan Created (Claude)
Comprehensive 8-phase TDD implementation plan:
- Phase 0: Regression Test Suite (5 days) - FOUNDATION
- Phase 1: Feature Flags (2 days)
- Phase 2: Database Schema (3 days)
- Phase 3: Embedding Service (4 days)
- Phase 4: Vector Search (5 days)
- Phase 5: Search API (4 days)
- Phase 6: Auto-Embedding (3 days)
- Phase 7: LLM Security (5 days)
- Phase 8: Monitoring & Docs (3 days)

**Total Timeline**: 34 days (7 weeks)

### 9. Documentation Request (User)
User requested comprehensive documentation before approving the plan.

**Current Status**: You are reading that documentation now.

---

## The Problem Statement

### Current System
A local self-hosted transcription application that:
- Processes audio/video files using WhisperX
- Provides speaker diarization
- Uses OpenAI for summarization
- Has hierarchical tagging system
- Stores data in SQLite database

### The Gap
The system lacks:
- Semantic search capabilities over transcript content
- RAG (Retrieval-Augmented Generation) for AI chatbot/agent features
- Vector-based similarity search
- Knowledge graph relationships
- Efficient context retrieval for LLM queries

### Business Need
User wants to build AI chatbot/agent features that can:
- Answer questions about meeting transcripts
- Find relevant segments across conversations
- Provide context-aware responses
- Discover relationships between topics

**This requires RAG capabilities that don't exist yet.**

---

## The Solution: TDD-Based HybridRAG Migration

### Core Strategy
Implement HybridRAG architecture using **strict Test-Driven Development** with **dual-mode operation** to ensure zero risk to existing functionality.

### Dual-Mode Operation
```
┌─────────────────────────────────────┐
│     Start Application               │
│                                     │
│  ./start              (legacy)     │
│  ./start --new        (HybridRAG)  │
└─────────────────────────────────────┘
                │
                ▼
    ┌───────────────────────┐
    │  Feature Flag Check   │
    │  HYBRIDRAG_ENABLED    │
    └───────────────────────┘
            │         │
            │         │
     false  │         │  true
            │         │
            ▼         ▼
    ┌──────────┐  ┌──────────────┐
    │  Legacy  │  │  HybridRAG   │
    │   Mode   │  │     Mode     │
    └──────────┘  └──────────────┘
         │              │
         │              │
         ▼              ▼
    Same API      Same API
    Endpoints     Endpoints
         │              │
         │              │
         ▼              ▼
    SQL-only     SQL + Vector
    Search       Search
```

### Why Dual-Mode?
1. **Risk Mitigation**: Legacy mode always available as fallback
2. **Feature Parity Validation**: Can compare results between modes
3. **Gradual Rollout**: Can test HybridRAG with subset of users
4. **Easy Rollback**: Just remove `--new` flag if issues occur
5. **Clean Migration Path**: Delete legacy code when confident

---

## Critical User Requirements (NON-NEGOTIABLE)

### 1. Feature Flag `--new` for Dual-Mode Operation
**Requirement**: Both modes must coexist without interference
- `./start` runs in legacy mode (default)
- `./start --new` runs in HybridRAG mode
- Feature flag read from environment: `HYBRIDRAG_ENABLED`
- Flag cannot be overridden via API (security requirement)
- Response headers indicate active mode for debugging

**Testing Requirement**: Every feature must work in BOTH modes

### 2. Data Persistence VITAL - Zero Data Loss
**Requirement**: Absolute data protection throughout migration
- All database migrations must be idempotent
- Must be able to run migrations multiple times safely
- Rollback capability required for every migration
- Data validation before and after migrations
- No data modification without explicit user action

**Testing Requirement**:
- Migration tests run before/after schema changes
- Data integrity checks in every migration
- Automated backup verification

### 3. 100% Feature Parity
**Requirement**: Existing features work identically in both modes
- All 27 API endpoints behave the same
- Response schemas identical (except new fields in HybridRAG mode)
- Error handling consistent
- Performance within acceptable tolerance (no more than 20% slower)

**Testing Requirement**:
- Comparison tests verify outputs match
- API contract tests for all endpoints
- Regression tests ensure no breaking changes

### 4. TDD Discipline - Tests First, Always
**Requirement**: Strict RED-GREEN-REFACTOR cycle
- RED: Write test first (it fails)
- GREEN: Write minimal code to make it pass
- REFACTOR: Clean up while keeping tests green

**Phase 0 is MANDATORY**:
- Write ALL regression tests BEFORE starting implementation
- These tests become the safety net for all changes
- Cannot proceed to Phase 1 until Phase 0 is 100% complete

**Testing Requirement**:
- Every feature has tests written BEFORE implementation
- No code commits without corresponding tests
- Coverage must stay ≥82% (current baseline)

### 5. Security Paramount - No Compromises
**Requirement**: OWASP Top 10 for LLMs 2025 compliance mandatory
- Every OWASP vulnerability must have tests
- Security tests must pass before feature acceptance
- Input validation for all user data
- Output sanitization for all responses
- Rate limiting on LLM API calls
- PII detection and redaction

**Testing Requirement**:
- Security test suite in Phase 0
- Security tests for each new feature
- Penetration testing scenarios
- LLM-specific attack simulations

### 6. Easy Legacy Removal - Code Organization
**Requirement**: Structure code so legacy can be cleanly deleted
- Mark all legacy-only code with comments
- Use clear branching patterns for dual-mode logic
- Document files to delete on rollover
- Document files to simplify on rollover

**Implementation Pattern**:
```python
# services/search_service.py

from config import get_settings

def search_conversations(query: str):
    """Search conversations - supports dual mode"""
    settings = get_settings()

    if settings.hybridrag_enabled:
        # HybridRAG: Vector + SQL search
        return _search_hybridrag(query)
    else:
        # LEGACY: SQL-only search - DELETE ON ROLLOVER
        return _search_legacy(query)

# LEGACY FUNCTION - DELETE ON ROLLOVER
def _search_legacy(query: str):
    # SQL keyword search logic
    pass

def _search_hybridrag(query: str):
    # Vector + SQL search logic
    pass
```

**Documentation Required**:
- `LEGACY_REMOVAL.md` - List of files/functions to delete
- `ROLLOVER_CHECKLIST.md` - Steps to complete migration
- Code comments marking legacy sections

---

## Key Architectural Decisions

### TDD Approach: Hybrid Methodology

**Phase 0**: All Regression Tests Upfront
- Write comprehensive test suite for current system
- Establish safety net before any changes
- Baseline for comparison testing

**Phase 1-8**: RED-GREEN-REFACTOR Per Phase
- Each phase follows strict TDD cycle
- Tests written before implementation
- Refactoring only after tests pass

**Why Hybrid?**
- Phase 0 provides foundation and safety
- Per-phase TDD maintains discipline
- Balances upfront investment with iterative development

### Test Levels: Comprehensive Coverage

**Unit Tests**:
- Test individual functions/methods
- Mock external dependencies
- Fast execution (< 1 second per test)
- Located: `backend/tests/test_services/`

**Integration Tests**:
- Test cross-service workflows
- Use real database (test instance)
- Slower execution (acceptable)
- Located: `backend/tests/test_integration/`

**API Contract Tests**:
- Test all 27 endpoints
- Validate request/response schemas
- Test error cases
- Located: `backend/tests/test_api_contracts/`

### Dual-Mode Testing Strategy

**Separate Test Suites**:
```bash
# Legacy mode tests
HYBRIDRAG_ENABLED=false pytest backend/tests/

# HybridRAG mode tests
HYBRIDRAG_ENABLED=true pytest backend/tests/

# Run both modes
pytest backend/tests/ --dual-mode
```

**Comparison Tests**:
```python
# tests/test_dual_mode/test_search_parity.py

def test_search_results_equivalent():
    """Verify legacy and HybridRAG return same results"""
    query = "meeting about budget"

    # Get legacy results
    legacy_results = search_legacy(query)

    # Get HybridRAG results
    hybridrag_results = search_hybridrag(query)

    # Compare (order may differ, but content should match)
    assert set(legacy_results.ids) == set(hybridrag_results.ids)
```

### Security Testing: OWASP Top 10 Coverage

**Every vulnerability gets tests**:
- LLM01: Prompt Injection → `test_prompt_injection_blocked()`
- LLM02: Sensitive Info → `test_pii_not_in_embeddings()`
- LLM05: Output Handling → `test_output_sanitization()`
- LLM06: Excessive Agency → `test_api_rate_limiting()`
- LLM10: Unbounded Consumption → `test_token_limits_enforced()`

**Security test execution**:
```bash
# Run all security tests
pytest backend/tests/test_security/ -v

# Run specific OWASP tests
pytest backend/tests/test_security/ -k "prompt_injection"
```

### Migration Testing: Data Protection

**Required migration tests**:
1. **Schema Validation**: Database structure correct after migration
2. **Data Preservation**: All existing data intact
3. **Idempotency**: Can run migration multiple times safely
4. **Rollback**: Can revert to previous state
5. **Foreign Keys**: Relationships maintained

**Migration test pattern**:
```python
def test_migration_idempotent():
    """Migration can run multiple times safely"""
    # Run migration
    run_migration("add_embeddings_tables")

    # Verify schema
    assert table_exists("conversation_embeddings")

    # Run again
    run_migration("add_embeddings_tables")

    # Should still work, no errors
    assert table_exists("conversation_embeddings")
```

### Performance Testing: Separate Benchmarks

**Baseline establishment**:
- Measure current system performance
- Establish acceptable thresholds
- Document baseline metrics

**Performance comparison**:
```python
@pytest.mark.benchmark
def test_search_performance_legacy():
    """Benchmark legacy search"""
    with measure_time() as timer:
        search_legacy("test query")

    assert timer.elapsed < 100  # ms

@pytest.mark.benchmark
def test_search_performance_hybridrag():
    """Benchmark HybridRAG search"""
    with measure_time() as timer:
        search_hybridrag("test query")

    # Allow 20% slower for HybridRAG
    assert timer.elapsed < 120  # ms
```

### Code Organization: Legacy Removal Strategy

**Marking Convention**:
```python
# LEGACY FUNCTION - DELETE ON ROLLOVER
def old_function():
    pass

# SIMPLIFY ON ROLLOVER - Remove else branch
if settings.hybridrag_enabled:
    new_logic()
else:
    # LEGACY - DELETE ON ROLLOVER
    old_logic()
```

**Files to Track**:
- `LEGACY_REMOVAL.md`: Files to delete entirely
- `LEGACY_SIMPLIFICATION.md`: Files to simplify (remove branches)
- `MIGRATION_COMPLETE.md`: Rollover checklist

---

## Technology Stack Decisions

### Dependency Version Policy

**Philosophy**: Use the latest stable versions of all dependencies without version pinning unless there's a specific, unmitigatable breaking change.

**Rationale**:
- **Security**: Latest versions include critical security fixes
- **Features**: Access to newest capabilities and performance improvements
- **Maintainability**: Reduced technical debt from outdated dependencies
- **Best Practices**: Breaking changes should be addressed through code updates, not version avoidance

**Current Minimum Versions**:
- **FastAPI**: `>=0.118.2` (ensures modern dependency exception handling pattern)
- **sentence-transformers**: No version constraint (use latest)
- **ChromaDB**: No version constraint (use latest)
- **Alembic**: No version constraint (use latest)
- **Pytest**: No version constraint (use latest)
- **Other dependencies**: No version constraints unless specific incompatibility exists

### FastAPI Modern Dependency Pattern

**Version**: 0.118.2+ (using latest available)

**Modern Exception Handling Pattern**:
FastAPI 0.118.2+ uses a modern pattern for yield-based dependencies that prevents memory leaks and ensures proper exception propagation.

**Required Pattern**:
```python
def get_db():
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()  # Rollback transaction on error
        raise          # Re-raise for FastAPI to handle
    finally:
        db.close()     # Always close session
```

**Why This Matters**:
- **Memory Safety**: Prevents connection pool leaks
- **Transaction Integrity**: Ensures rollback on errors
- **Exception Handling**: Allows FastAPI to properly handle and log exceptions
- **Security**: Prevents DoS via resource exhaustion (OWASP LLM10)

**Implementation**: All database dependencies in `backend/dependencies.py` follow this pattern.

**Reference**: This is the recommended FastAPI best practice, not a workaround. The old pattern (without exception handling) had a memory leak bug that was fixed in 0.118.2.

### Embedding Model: sentence-transformers/all-MiniLM-L6-v2

**Selected**: all-MiniLM-L6-v2 (384-dimensional embeddings)

**Why This Model**:
- Lightweight and fast (perfect for local deployment)
- Proven performance on semantic similarity
- Well-supported by sentence-transformers library
- Runs efficiently on CPU (GPU optional)
- 384 dimensions balances accuracy and storage

**NOTE ON MODEL SELECTION**:
Original research suggested newer models:
- Qwen3-Embedding-0.6B (higher accuracy, more complex)
- BGE-M3 (multilingual, larger)

**Decision rationale**: Start with all-MiniLM-L6-v2 for simplicity. Can upgrade to newer models in future without architecture changes (embeddings are isolated in service layer).

**Installation**:
```bash
pip install sentence-transformers
```

**Usage**:
```python
from sentence_transformers import SentenceTransformer

model = SentenceTransformer('all-MiniLM-L6-v2')
embeddings = model.encode(["text to embed"])
```

### Vector Database: ChromaDB

**Selected**: ChromaDB (persistent, local)

**Why ChromaDB**:
- Designed for Python/FastAPI applications
- Persistent storage (survives restarts)
- Simple API for add/search/delete
- Supports metadata filtering
- No external services required (local deployment)
- Cosine similarity built-in

**Installation**:
```bash
pip install chromadb
```

**Storage location**: `backend/chroma_storage/`

**Usage**:
```python
import chromadb

client = chromadb.PersistentClient(path="./chroma_storage")
collection = client.get_or_create_collection("conversations")
collection.add(embeddings=embeddings, metadatas=metadata, ids=ids)
results = collection.query(query_embeddings=query_emb, n_results=10)
```

### Search Strategy: Cosine Similarity

**Algorithm**: Cosine similarity for vector search

**Why Cosine Similarity**:
- Standard for semantic similarity
- Scale-invariant (works with normalized vectors)
- Efficient to compute
- Well-supported by ChromaDB

**Search Process**:
1. User query → embedding
2. Query embedding vs all conversation embeddings
3. Return top-k most similar (cosine similarity score)
4. Combine with metadata filters (date, tags, speakers)

### Security Components

**Input Validation**:
- Pattern-based injection detection (regex for common attacks)
- Whitelist validation where possible
- Length limits on all inputs
- Type checking via Pydantic schemas

**PII Detection**:
```python
PII_PATTERNS = {
    'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
    'phone': r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b',
    'ssn': r'\b\d{3}-\d{2}-\d{4}\b',
    'credit_card': r'\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b'
}
```

**Output Sanitization**:
- HTML entity encoding for web display
- JSON escaping for API responses
- Remove any PII before returning results
- Filter sensitive system information

**Rate Limiting**:
- 10 requests/minute per endpoint (default)
- 100 requests/hour for LLM API calls
- Configurable via `config.py`
- Redis-based (optional) or in-memory tracking

**Content Filtering**:
- Detect prompt injection patterns
- Block multi-turn jailbreak attempts
- Validate output doesn't contain injected prompts
- Reduces attack success by 89.2% (research finding)

---

## Research Findings Summary

### Why Original Plan Needed Updates

**Original Plan Issues**:
1. **Outdated Embedding Model**: bge-small-en-v1.5 (2023)
   - Newer models available: Qwen3-Embedding-0.6B, BGE-M3
   - Better performance and efficiency

2. **Missing Security**: No OWASP Top 10 for LLMs coverage
   - 2025 standard not considered
   - LLM-specific attacks not addressed

3. **Simple Vector Search**: No GraphRAG or multi-vector retrieval
   - Modern RAG systems use hybrid approaches
   - Graph relationships improve context

4. **No TDD Methodology**: Implementation-first approach
   - Higher risk of breaking existing features
   - No regression safety net

### OWASP Top 10 for LLMs 2025 (CRITICAL)

**LLM01: Prompt Injection** (HIGHEST RISK)
- **Attack**: Malicious prompts manipulate LLM behavior
- **Types**: Direct injection, indirect (via embeddings), multi-turn
- **Success Rate**: 92.78% for multi-turn attacks without defenses
- **Mitigation**: Input validation, content filtering, output checking
- **Test**: `test_prompt_injection_blocked()`

**LLM02: Sensitive Information Disclosure**
- **Attack**: LLM leaks PII, credentials, or confidential data
- **Vectors**: Training data, embeddings, context windows
- **Mitigation**: PII detection/redaction, data sanitization
- **Test**: `test_pii_not_in_embeddings()`

**LLM05: Improper Output Handling**
- **Attack**: Unsanitized LLM output causes XSS, injection, etc.
- **Vectors**: HTML injection, JavaScript injection, SQL injection
- **Mitigation**: Output sanitization, encoding, validation
- **Test**: `test_output_sanitization()`

**LLM06: Excessive Agency**
- **Attack**: LLM performs actions beyond intended scope
- **Vectors**: API calls, system commands, data modifications
- **Mitigation**: Least privilege, action validation, rate limiting
- **Test**: `test_api_rate_limiting()`

**LLM10: Unbounded Consumption**
- **Attack**: Resource exhaustion via excessive requests
- **Vectors**: DoS, large context windows, repeated queries
- **Mitigation**: Rate limiting, token limits, timeout enforcement
- **Test**: `test_token_limits_enforced()`

**NEW: Vector/Embedding Weaknesses**
- **Attack**: Manipulate embeddings to poison search results
- **Vectors**: Adversarial embeddings, zero-click injection
- **Mitigation**: Embedding validation, anomaly detection
- **Test**: `test_embedding_security()`

### Attack Techniques & Success Rates

**Multi-Turn Jailbreak Attacks**: 92.78% success rate
- Gradual manipulation across conversation turns
- Each turn seems benign, combined effect is malicious
- Defense: Multi-turn context tracking, behavior analysis

**Chain-of-Thought Hijacking**
- Exploit LLM reasoning process
- Inject false premises in reasoning chain
- Defense: Validate reasoning steps, output checking

**Zero-Click Prompt Injection**
- Inject via embeddings (invisible to user)
- Triggers when embedding is retrieved
- Defense: Embedding sanitization, source validation

**Content Filtering Effectiveness**: 89.2% attack reduction
- Pattern-based detection of common attacks
- Continuous updating of attack signatures
- Combined with other defenses for layered security

### 2025 RAG Best Practices

**Multi-Vector Retrieval**:
- Don't rely on single embedding per document
- Create multiple embeddings per conversation (title, segments, summary)
- Improves retrieval relevance

**GraphRAG Integration**:
- Build knowledge graphs from conversations
- Capture entity relationships (speakers, topics, dates)
- Enables graph-based reasoning

**Hybrid Search**:
- Combine vector search with keyword/SQL search
- Best of both: semantic understanding + exact matching
- Improves precision and recall

**Metadata Filtering**:
- Filter vector search by structured metadata
- Date ranges, tags, speakers, confidence scores
- Reduces search space, improves performance

---

## What Makes This Plan Different

### 1. Tests Before Code (TDD)
**Standard approach**: Write code, then test
**Our approach**: Write tests FIRST, then code

**Why it matters**:
- Tests define the specification
- Impossible to skip testing
- Refactoring is safer
- Regression protection from day one

### 2. Security Testing for Every OWASP Vulnerability
**Standard approach**: Security as afterthought, penetration testing at end
**Our approach**: Security tests in Phase 0, security verification in every phase

**Why it matters**:
- LLM security is NEW (2025 standards)
- Vulnerabilities caught early are cheaper to fix
- Security by design, not bolted on

### 3. Dual-Mode Operation (Legacy + HybridRAG)
**Standard approach**: Feature flags for new features, replace old code
**Our approach**: Both systems run in parallel, full feature parity required

**Why it matters**:
- Zero-risk migration (can always fall back)
- Comparison testing validates parity
- Users can A/B test
- Clean rollback path

### 4. Phase 0 Writes ALL Regression Tests FIRST
**Standard approach**: Write tests as you implement features
**Our approach**: Comprehensive regression suite BEFORE touching code

**Why it matters**:
- Current system behavior is documented in tests
- Any breaking change immediately visible
- Safety net for all future work
- Forces complete understanding of current system

### 5. Every Phase Follows RED-GREEN-REFACTOR
**Standard approach**: Implement feature, test it, move on
**Our approach**: Fail test, pass test, refactor, repeat

**Why it matters**:
- Ensures minimal code (no over-engineering)
- Refactoring is safe (tests stay green)
- Design emerges from tests
- Quality is built in, not inspected in

### 6. Code Structured for Easy Legacy Removal
**Standard approach**: Feature flags everywhere, legacy code lingers
**Our approach**: Clear marking, documented removal plan, clean branching

**Why it matters**:
- Technical debt doesn't accumulate
- Clear path to completion
- Code stays maintainable
- Future developers know what to delete

---

## Implementation Phases Overview

### Phase 0: Regression Test Suite (5 days) - FOUNDATION
**Objective**: Create comprehensive safety net before any changes

**Deliverables**:
- `test_api_contracts/test_all_endpoints.py` (27 endpoints)
- `test_security/test_baseline_security.py` (input validation, file upload)
- `test_dual_mode/test_comparison_framework.py` (comparison infrastructure)
- `test_migrations/test_migration_framework.py` (migration safety)
- `test_performance/test_baseline_benchmarks.py` (performance baselines)

**Success Criteria**:
- All tests pass with current implementation
- 100% endpoint coverage
- Coverage maintained at 82%+
- No new dependencies

**DO NOT SKIP THIS PHASE**: Everything else depends on these tests.

### Phase 1: Feature Flags (2 days) - TDD CYCLE 1
**Objective**: Implement dual-mode infrastructure

**RED**: Write tests for feature flag behavior
**GREEN**: Implement feature flag config and middleware
**REFACTOR**: Clean up configuration management

**Deliverables**:
- `config.py` with `HYBRIDRAG_ENABLED` setting
- `services/feature_flags.py`
- `middleware/feature_flag_middleware.py`
- Modified `./start` script to parse `--new` flag

### Phase 2: Database Schema (3 days) - TDD CYCLE 2
**Objective**: Add embedding storage without breaking existing data

**RED**: Write migration tests
**GREEN**: Create Alembic migration for embedding tables
**REFACTOR**: Add helper methods to models

**Deliverables**:
- `conversation_embeddings` table
- `segment_embeddings` table
- Updated `models.py`
- Alembic migration file

### Phase 3: Embedding Service (4 days) - TDD CYCLE 3
**Objective**: Generate and store embeddings securely

**RED**: Write embedding generation tests
**GREEN**: Implement embedding service with PII detection
**REFACTOR**: Optimize batch processing

**Deliverables**:
- `services/embedding_service.py`
- PII detection patterns
- Text sanitization functions
- Save/retrieve methods

### Phase 4: Vector Search (5 days) - TDD CYCLE 4
**Objective**: Implement ChromaDB search with security

**RED**: Write vector search tests
**GREEN**: Implement ChromaDB integration
**REFACTOR**: Extract ChromaDB configuration

**Deliverables**:
- `services/vector_search_service.py`
- ChromaDB client initialization
- Query sanitization
- DoS prevention

### Phase 5: Search API (4 days) - TDD CYCLE 5
**Objective**: Expose search endpoint with dual-mode support

**RED**: Write search endpoint tests
**GREEN**: Implement search router
**REFACTOR**: Extract search logic

**Deliverables**:
- `routers/search.py`
- Dual-mode search implementation
- Legacy keyword search method

### Phase 6: Auto-Embedding (3 days) - TDD CYCLE 6
**Objective**: Automatically embed new transcriptions

**RED**: Write auto-embedding tests
**GREEN**: Integrate embedding into transcription pipeline
**REFACTOR**: Extract embedding pipeline

**Deliverables**:
- Modified `conversation_service.process_transcription()`
- Bulk embed endpoint for existing conversations

### Phase 7: LLM Security (5 days) - TDD CYCLE 7
**Objective**: Implement all OWASP Top 10 mitigations

**RED**: Write security vulnerability tests
**GREEN**: Implement security hardening
**REFACTOR**: Optimize pattern matching

**Deliverables**:
- `services/llm_security.py`
- Prompt injection detection
- PII redaction
- Output sanitization
- `services/rate_limiter.py`

### Phase 8: Monitoring & Docs (3 days) - TDD CYCLE 8
**Objective**: Observability and documentation

**RED**: Write monitoring tests
**GREEN**: Implement metrics collection
**REFACTOR**: Optimize metrics storage

**Deliverables**:
- `services/metrics_service.py`
- Enhanced health checks
- `HYBRIDRAG_MIGRATION.md`
- `SECURITY.md`
- `BENCHMARKS.md`

---

## Current Status & Next Steps

### Current Status
**✅ PHASE 0 COMPLETE - FOUNDATION READY**

- ✅ Pre-Phase 0: FastAPI upgraded to 0.121.2 with modern patterns
- ✅ Phase 0: Regression test suite complete (49 new tests)
- ✅ All 198 tests passing (149 existing + 49 new)
- ✅ Zero regressions introduced
- ✅ Feature branch created: `feature/hybridrag-tdd`
- ✅ 4 commits with comprehensive test frameworks

**Phase 0 Deliverables**:
1. API Contract Tests (20 tests) - All 27 endpoints covered
2. Security Baseline Tests (13 tests) - OWASP baseline established
3. Dual-Mode Comparison Framework (4 tests) - Ready for Phase 5-6
4. Migration Testing Framework (4 tests) - Ready for Phase 2
5. Performance Baselines (8 tests) - Thresholds documented

**READY FOR**: Phase 1 (Feature Flags) - 2 days estimated

### What Needs to Happen Next

1. **User Reviews This Documentation**
   - User reads all documentation files
   - User asks clarifying questions
   - User approves or requests modifications

2. **User Approves Plan**
   - Explicit approval to proceed
   - Confirmation of timeline (34 days acceptable)
   - Confirmation of technology choices

3. **Create Feature Branch**
   ```bash
   git checkout -b feature/hybridrag-tdd
   git push -u origin feature/hybridrag-tdd
   ```

4. **Start Phase 0 (MANDATORY FIRST STEP)**
   - Create test directory structure
   - Write API contract tests for all 27 endpoints
   - Write baseline security tests
   - Write dual-mode comparison framework
   - Write migration testing framework
   - Write performance benchmarks
   - Verify all tests pass with current implementation

5. **DO NOT SKIP PHASE 0**
   - Phase 0 is the foundation for everything else
   - Cannot proceed to Phase 1 until Phase 0 is 100% complete
   - This is non-negotiable per TDD methodology

### Test Execution Commands

```bash
# Run all tests
pytest backend/tests/ -v --cov=backend --cov-report=html --cov-fail-under=82

# Run specific test categories
pytest backend/tests/test_api_contracts/ -v      # API tests
pytest backend/tests/test_security/ -v           # Security tests
pytest backend/tests/test_dual_mode/ -v          # Dual-mode tests
pytest backend/tests/test_migrations/ -v         # Migration tests
pytest backend/tests/test_performance/ -v        # Performance tests

# Run by mode
HYBRIDRAG_ENABLED=false pytest backend/tests/ -v    # Legacy mode
HYBRIDRAG_ENABLED=true pytest backend/tests/ -v     # HybridRAG mode

# Run coverage report
pytest backend/tests/ --cov=backend --cov-report=html
open htmlcov/index.html
```

### Key Reminders for Implementation

**TDD Discipline**:
- RED: Write test, watch it fail
- GREEN: Write minimal code to pass
- REFACTOR: Clean up while tests stay green
- Repeat for every feature

**Security First**:
- Test every OWASP vulnerability
- No compromises on security
- Security tests in every phase

**Dual-Mode Testing**:
- Both modes must work
- Feature parity required
- Comparison tests verify equivalence

**Data Protection**:
- Zero data loss
- Idempotent migrations
- Backup before each phase

---

## Documentation References

This master context document is part of a comprehensive documentation suite:

1. **hybridrag-tdd-context.md** (THIS FILE) - Master context and overview
2. **hybridrag-tdd-tasks.md** - Detailed task breakdown with checkboxes
3. **hybridrag-tdd-architecture.md** - Architecture diagrams and data models
4. **hybridrag-security-requirements.md** - OWASP Top 10 security details
5. **hybridrag-research-findings.md** - Complete research notes and sources
6. **next-steps.md** - Immediate action items and checklists

**Read all six documents before starting implementation.**

---

## Critical Success Factors

### Must-Haves for Success
1. Complete Phase 0 before ANY implementation
2. Follow RED-GREEN-REFACTOR strictly
3. Both modes pass all tests
4. Zero data loss in migrations
5. 82%+ test coverage maintained
6. All OWASP vulnerabilities tested
7. User approval before proceeding

### Red Flags (Stop and Reassess If...)
- Tempted to skip tests
- Tempted to skip Phase 0
- Coverage drops below 82%
- Tests failing in either mode
- Migration tests fail
- Security tests fail
- Thinking "I'll add tests later"

### Communication
If you're an AI agent continuing this work:
- Read ALL six documentation files
- Ask user for clarification if anything is unclear
- Confirm phase completion before proceeding
- Report test failures immediately
- Don't make assumptions about security

---

## Conclusion

This is a comprehensive, security-first, TDD-based migration to HybridRAG architecture. The plan prioritizes:

1. **Safety** - Dual-mode operation, extensive testing
2. **Security** - OWASP Top 10 compliance, LLM-specific defenses
3. **Quality** - TDD methodology, 82%+ coverage
4. **Maintainability** - Clean code organization, clear legacy removal path

**Timeline**: 34 days (7 weeks)
**Risk Level**: LOW (with strict TDD adherence)
**Data Loss Risk**: ZERO (with migration tests)

**The next step is user approval. Once approved, start with Phase 0 - no exceptions.**

---

**Document Version**: 1.0
**Last Updated**: 2025-01-15
**Author**: Claude (planning session)
**Status**: Awaiting approval
