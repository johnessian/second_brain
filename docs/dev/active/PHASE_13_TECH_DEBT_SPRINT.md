# Phase 13: Technical Debt Sprint - Implementation Plan

**Status:** PLANNING COMPLETE - READY FOR EXECUTION
**Created:** 2025-01-23
**Last Updated:** 2025-01-23
**Duration:** 6 weeks (estimated 240 hours)
**Approach:** Test-First Development (TDD) with Comprehensive Modernization

---

## Quick Start

**Current State:**
- ✅ Technical debt audit complete (87 items identified)
- ✅ AI model research complete (upgrade path identified)
- ✅ Implementation plan created and approved
- 🔄 **NEXT:** Execute Week 1 Critical Fixes

**To Resume:**
```bash
# 1. Review this document
# 2. Check SESSION-HANDOFF.md for current system state
# 3. Start with Week 1, Day 1 tasks
# 4. Use TDD approach for all fixes
```

---

## Executive Summary

Phase 13 addresses all accumulated technical debt while modernizing the codebase architecture, updating AI models to latest versions, and establishing production-ready infrastructure.

**Key Outcomes:**
- 87 technical debt items resolved
- AI models upgraded to latest versions (6x faster transcription)
- Repository pattern implemented
- Test coverage >90%
- Production-ready Docker deployment
- CI/CD pipeline operational

---

## Integration with Master Roadmap

```
✅ Phases 0-8, 12: Complete (9/17 phases done)
🚧 Phase 13: TECHNICAL DEBT SPRINT ← WE ARE HERE
📋 Phase 14: Model Benchmarking & Evaluation (NEW - after Phase 13)
📋 Phase 9: Advanced Error Handling (after Phase 14)
📋 Phases 10-11, 15-17: Continue as planned
```

**Strategic Decision:** Complete Phase 13 before Phase 14 (model benchmarking) to ensure clean foundation.

**Note:** Phase 14 (Model Benchmarking) was inserted after Phase 13. Original phases 14-16 are now 15-17.

---

## Technical Debt Inventory (87 Items)

### By Priority
- **CRITICAL:** 12 items (Week 1 - Zero Tolerance)
- **HIGH:** 23 items (Weeks 2-4)
- **MEDIUM:** 32 items (Weeks 3-5)
- **LOW:** 20 items (Week 6)

### By Category
1. Code Quality Issues: 28 items
2. Architecture & Design: 18 items
3. Testing Gaps: 15 items
4. Documentation Debt: 12 items
5. Configuration & Infrastructure: 8 items
6. Dependencies & Security: 6 items
7. Frontend-Specific: 5 items
8. Backend-Specific: 7 items

### Critical Items (Week 1)

1. **Deprecated datetime.utcnow()** (CRITICAL)
   - Files: `backend/queue_worker.py` (lines 193, 216, 276), `backend/services/metrics_service.py`
   - Fix: Replace with `datetime.now(timezone.utc)`
   - Impact: Breaks in Python 3.13+

2. **Outdated Dependencies** (CRITICAL)
   - cryptography: 41.0.7 → 46.0.3 (CVE fixes)
   - certifi: 2023.11.17 → 2025.11.12
   - idna: 3.6 → 3.11

3. **Pyannote Version Mismatch** (CRITICAL) ⭐ NEW
   - Current: 3.3.2 with warnings
   - Target: 3.4.0 (stable, pinned dependencies)
   - Impact: Eliminates 11 deprecation warnings

4. **Database Session Management** (CRITICAL)
   - Files: `backend/summarization.py` (lines 96, 112, 199, 214), `backend/middleware/exception_handlers.py` (line 58)
   - Fix: Add rollback/finally blocks
   - Impact: Prevents connection leaks (OWASP LLM10)

5. **Duplicate get_db()** (HIGH)
   - Files: `backend/database.py`, `backend/dependencies.py`
   - Fix: Delete from database.py, keep only dependencies.py version

6. **Missing Environment Validation** (HIGH)
   - Add Pydantic validators for required env vars
   - Fail fast at startup if missing

7. **Pin All Dependencies** (CRITICAL)
   - Replace `>=` with `==` in requirements.txt
   - Ensure reproducible builds

8. **Verify Alembic Migrations** (CRITICAL)
   - Check migration completeness
   - Test up/down migrations

9. **Missing Integration Tests** (CRITICAL)
   - End-to-end transcription workflow
   - Queue worker scenarios
   - WebSocket failures

---

## AI Model Modernization (Week 2) ⭐ NEW

### Current Model Status

**WhisperX:**
- Current: 3.3.1
- Latest: 3.7.4
- Action: Safe upgrade

**Whisper Model:**
- Current: large-v2
- Recommended: large-v3-turbo
- Improvement: 6x faster transcription
- Quality: ~99% match with large-v2 (~1% WER difference)

**Pyannote:**
- Current: 3.3.2 (with warnings)
- Target: 3.4.0 (stable)
- Note: Avoid 4.x (breaking changes - requires torchcodec)

**Model Cache Location:**
- `~/.cache/huggingface/hub/`

**Startup Model Loading:**
- File: `backend/main.py` lines 76-89
- Function: `@app.on_event("startup")`
- Time: 10-30 seconds

### Week 2 Tasks

**Day 1-2: Model Version Management**

1. **Create Model Version Checker Script** (6 hours)
   - File: `backend/scripts/check_model_versions.py`
   - Features:
     - Display current vs latest versions
     - Show cached models and disk usage
     - Recommend upgrade path
   - Output example:
     ```
     Current Model Versions:
       WhisperX: 3.3.1 → 3.7.4 available ⬆️
       Whisper Model: large-v2 → large-v3-turbo available ⬆️ (6x faster!)
       Pyannote: 3.3.2 → 3.4.0 recommended ✓
     ```

2. **Update WhisperX Package** (3 hours)
   - Update requirements.txt: `whisperx==3.7.4`
   - Test with existing conversations
   - Verify quality maintained

3. **Implement Startup Model Version Logging** (2 hours)
   - File: `backend/transcription.py` (in `load_models()`)
   - Add logging for all model versions
   - Expected output:
     ```
     ============================================================
     MODEL VERSIONS
     ============================================================
     WhisperX: 3.7.4
     Whisper Model: large-v3-turbo
     Pyannote Audio: 3.4.0
     PyTorch: 2.6.0+cu124
     Device: cuda
     Compute Type: int8
     ============================================================
     ```

**Day 3-5: Model Upgrade & Configuration**

4. **Add Model Update Configuration** (4 hours)
   - Files: `backend/config.py`, `backend/.env.example`
   - New settings:
     ```python
     CHECK_MODEL_UPDATES_ON_STARTUP: bool = True
     AUTO_UPDATE_MODELS: bool = False
     WHISPER_MODEL_VERSION: Optional[str] = None  # None = latest
     MODEL_UPDATE_CHECK_INTERVAL_HOURS: int = 24
     ```

5. **Implement Startup Model Version Check** (6 hours)
   - File: `backend/main.py` (modify startup event)
   - Add background task to check HuggingFace for updates
   - Non-blocking check (doesn't delay startup)
   - Logs update availability without auto-downloading

6. **Test & Deploy Whisper large-v3-turbo** (8 hours)
   - Benchmark speed/quality vs large-v2
   - Expected: 6x speed improvement
   - Update .env: `WHISPER_MODEL_SIZE=large-v3-turbo`
   - Document findings

---

## Week 1: CRITICAL Fixes (Zero Tolerance)

### Day 1-2: Security & Dependencies (8 hours)

#### Task 1.1: Update Security-Critical Dependencies (4 hours)
**TDD Approach:**
1. Write integration test verifying CVE patches applied
2. Update packages: `pip install --upgrade cryptography certifi idna`
3. Run `safety check` to verify no vulnerabilities
4. Run all tests

**Commands:**
```bash
cd backend
source venv/bin/activate
pip install --upgrade cryptography certifi idna
safety check
pytest
```

**Files:** `backend/requirements.txt`

#### Task 1.2: Pin All Dependencies (2 hours)
**TDD Approach:**
1. Write test that fails if unpinned dependencies detected
2. Run `pip freeze > requirements-pinned.txt`
3. Review and replace requirements.txt
4. Test in clean virtualenv

**Commands:**
```bash
pip freeze > requirements-pinned.txt
# Review and manually adjust minimums for critical packages
mv requirements-pinned.txt requirements.txt
```

#### Task 1.3: Fix Pyannote Version Mismatch (1 hour)
**TDD Approach:**
1. Write test checking pyannote version
2. Add to requirements.txt: `pyannote.audio==3.4.0`
3. Install and verify warnings gone

**Commands:**
```bash
# Add to requirements.txt
echo "pyannote.audio==3.4.0" >> requirements.txt
pip install -r requirements.txt
./be_start  # Verify no warnings in logs
```

**Expected:** Eliminates "Model was trained with pyannote.audio 0.0.1" warnings

### Day 2-3: Code Quality Critical (7 hours)

#### Task 1.4: Fix Deprecated datetime.utcnow() (2 hours)
**Files:**
- `backend/queue_worker.py` (lines 193, 216, 276)
- `backend/services/metrics_service.py`

**Fix Pattern:**
```python
# OLD (deprecated)
from datetime import datetime
created_at = datetime.utcnow()

# NEW (timezone-aware)
from datetime import datetime, timezone
created_at = datetime.now(timezone.utc)
```

**Commands:**
```bash
# Search for all occurrences
grep -rn "datetime.utcnow()" backend/

# After fixing, verify none remain
python -W error backend/main.py  # Warnings as errors
```

#### Task 1.5: Fix Database Session Management (3 hours)
**Files:**
- `backend/summarization.py` (lines 96, 112, 199, 214)
- `backend/middleware/exception_handlers.py` (line 58)

**Fix Pattern:**
```python
# OLD (BAD - connection leaks)
db = SessionLocal()
try:
    # operations
    db.close()  # Never reached if exception!
except Exception as e:
    logger.error(...)  # No db.close()!

# NEW (GOOD - proper cleanup)
db = SessionLocal()
try:
    # operations
except Exception:
    db.rollback()  # Rollback on error
    raise
finally:
    db.close()  # Always runs
```

**Test:** Write test that simulates exception during DB operation

#### Task 1.6: Remove Duplicate get_db() (2 hours)
**Files:**
- DELETE from: `backend/database.py` (lines 17-24)
- KEEP in: `backend/dependencies.py` (lines 12-34)

**TDD Approach:**
1. Write import test verifying single source
2. Delete from database.py
3. Update all imports
4. Run all tests

**Verification:**
```bash
grep -rn "def get_db" backend/  # Should show only one
```

### Day 4-5: Infrastructure & Testing (15 hours)

#### Task 1.7: Add Environment Validation (3 hours)
**File:** `backend/config.py`

**Implementation:**
```python
from pydantic_settings import BaseSettings
from pydantic import Field, field_validator

class Settings(BaseSettings):
    # Make required (remove Optional)
    HF_TOKEN: str
    OPENAI_API_KEY: str
    DATABASE_URL: str

    @field_validator('HF_TOKEN')
    def validate_hf_token(cls, v):
        if not v or v == "your_hugging_face_token_here":
            raise ValueError("HF_TOKEN must be set to valid token")
        return v
```

**Test:** Start app with missing env var, verify fails with clear error

#### Task 1.8: Verify Alembic Migrations (4 hours)
**Commands:**
```bash
cd backend

# Create test database
alembic upgrade head

# Verify schema matches models
python scripts/verify_database.py

# Test down migration
alembic downgrade -1

# Test up again (idempotency)
alembic upgrade head

# Check migration history
alembic history
```

**Files:** `backend/migrations/versions/205186adc9c5_add_embeddings_tables.py`

#### Task 1.9: Add Integration Tests for Critical Paths (8 hours)
**Files:** `backend/tests/test_integration/test_full_workflow.py`

**Test Cases:**
1. End-to-end transcription workflow
2. Queue worker failure and recovery
3. WebSocket connection failures
4. Database migration rollback

**Example Test:**
```python
def test_full_transcription_workflow(test_client, test_db):
    """Test complete flow from upload to completion."""
    # 1. Upload audio file
    response = test_client.post("/conversations/upload_audio", files=...)
    conversation_id = response.json()["id"]

    # 2. Wait for queue processing
    await_queue_completion(conversation_id)

    # 3. Verify conversation created with segments
    conv = test_client.get(f"/conversations/{conversation_id}")
    assert len(conv.json()["segments"]) > 0

    # 4. Verify embeddings generated (if HybridRAG enabled)
    if settings.HYBRIDRAG_ENABLED:
        embeddings = test_db.query(ConversationEmbedding).filter_by(...)
        assert embeddings.count() > 0

    # 5. Verify title generated
    assert conv.json()["title"] is not None
```

---

## Week 3: Configuration Modernization

### Day 1-3: Centralize Configuration (15 hours)

#### Task 3.1: Migrate All os.getenv() to Config (8 hours)
**Files to Update:**
- `backend/transcription.py` (lines 14-18, 41)
- `backend/database.py` (line 7)
- `backend/google_drive.py` (lines 21-22)
- `backend/services/conversation_service.py` (line 155)
- `backend/routers/conversations.py` (lines 404-405)
- `backend/routers/search.py` (line 25)

**Pattern:**
```python
# OLD
import os
model_size = os.getenv("WHISPER_MODEL_SIZE", "base")

# NEW
from backend.config import settings
model_size = settings.WHISPER_MODEL_SIZE
```

**TDD:** Write test that greps for `os.getenv()` and fails if found

**Verification:**
```bash
grep -r "os.getenv" backend/  # Should return only config.py
```

#### Task 3.2: Replace Feature Flag String Checks (3 hours)
**Pattern:**
```python
# OLD (error-prone)
if os.getenv("HYBRIDRAG_ENABLED", "false").lower() in ("true", "1", "yes"):

# NEW (type-safe)
if settings.HYBRIDRAG_ENABLED:
```

#### Task 3.3: Extract Hardcoded Values to Config (4 hours)
**Files:** `backend/queue_worker.py`, middleware files

**Add to config.py:**
```python
# Queue Worker Configuration
QUEUE_POLL_INTERVAL: int = 2  # seconds
WORKER_CRASH_RECOVERY_DELAY: int = 5  # seconds
MAX_WORKER_RETRIES: int = 3

# Error Handling Configuration
ERROR_DEDUP_WINDOW: int = 300  # seconds (5 minutes)
MAX_ERROR_LOG_SIZE: int = 1000
```

### Day 4-5: Logging Infrastructure (10 hours)

#### Task 3.4: Implement Proper Logging (6 hours)
**Files:** New `backend/logging_config.py`, update `backend/main.py`

**Features:**
- JSON structured logging
- Log rotation (10MB, keep 10 files)
- Separate file/console handlers
- Configurable log levels per module

#### Task 3.5: Add Request ID Tracing (4 hours)
**Files:** New `backend/middleware/request_id_middleware.py`

**Features:**
- Generate UUID for each request
- Add to all log entries
- Return in X-Request-ID header
- Use contextvars for thread safety

---

## Week 4: Architecture Modernization

### Day 1-3: Repository Pattern (36 hours)

#### Task 4.1: Design Repository Interfaces (8 hours)
**Files:**
- `backend/repositories/base.py`
- `backend/repositories/conversation_repository.py`
- `backend/repositories/speaker_repository.py`
- `backend/repositories/segment_repository.py`
- `backend/repositories/tag_repository.py`

**Base Repository:**
```python
from abc import ABC, abstractmethod
from typing import Generic, TypeVar, Optional, List

T = TypeVar('T')

class BaseRepository(ABC, Generic[T]):
    def __init__(self, db: Session):
        self.db = db

    @abstractmethod
    def get_by_id(self, id: int) -> Optional[T]:
        pass

    @abstractmethod
    def get_all(self, skip: int = 0, limit: int = 100) -> List[T]:
        pass

    @abstractmethod
    def create(self, entity: T) -> T:
        pass

    @abstractmethod
    def update(self, entity: T) -> T:
        pass

    @abstractmethod
    def delete(self, id: int) -> bool:
        pass
```

#### Task 4.2: Implement Repositories (16 hours)
**TDD Approach:**
1. Write repository unit tests with mock DB
2. Implement each repository
3. Test CRUD operations
4. Verify all queries extracted from services

#### Task 4.3: Refactor Services (12 hours)
**Pattern:**
```python
class ConversationService:
    def __init__(
        self,
        db: Session,
        conversation_repo: ConversationRepository = None
    ):
        self.db = db
        self.conversation_repo = conversation_repo or ConversationRepository(db)

    def get_by_id(self, id: int) -> Optional[Conversation]:
        return self.conversation_repo.get_by_id(id)
```

### Day 4-5: Domain Events (14 hours)

#### Task 4.4: Implement Event Bus (6 hours)
**Files:** New `backend/events.py`

**Features:**
- Simple in-memory event bus
- Subscribe/publish pattern
- Event logging
- Error handling in handlers

#### Task 4.5: Add Domain Events to Services (8 hours)
**Events:**
- conversation.created
- conversation.transcription_complete
- conversation.title_generated
- conversation.summary_generated
- conversation.deleted
- speaker.merged
- segment.reassigned

---

## Week 5: Testing Hardening

### Day 1-2: Error Path Testing (18 hours)

#### Task 5.1: OpenAI API Error Tests (6 hours)
**Test Scenarios:**
- Rate limit errors (429)
- Timeout errors
- Invalid API key errors
- Network failures

#### Task 5.2: WhisperX Error Tests (6 hours)
**Test Scenarios:**
- Model loading failure
- Out of memory errors
- CUDA errors
- Invalid audio format

#### Task 5.3: Database Error Tests (6 hours)
**Test Scenarios:**
- Connection failures
- Disk full
- Deadlocks
- Transaction rollback

### Day 3-5: Security & Performance (22 hours)

#### Task 5.4: Security Tests (8 hours)
**OWASP Top 10 Coverage:**
- SQL Injection
- XSS
- CSRF
- Authentication bypass
- Path traversal

#### Task 5.5: Performance Benchmarks (8 hours)
**Metrics:**
- API endpoint response times
- Database query performance
- Transcription speed
- Embedding generation speed

**Tool:** pytest-benchmark

#### Task 5.6: Concurrency Tests (6 hours)
**Scenarios:**
- Multiple queue items processing
- Concurrent API requests
- Race conditions
- Connection pool under load

---

## Week 6: Documentation & Polish

### Day 1-2: API Documentation (12 hours)

#### Task 6.1: Comprehensive Endpoint Docs (8 hours)
**Add to all endpoints:**
- Detailed docstrings
- Request/response examples
- Error codes documentation
- Usage examples with curl

#### Task 6.2: Architecture Decision Records (4 hours)
**ADRs to Create:**
1. Why SQLite instead of PostgreSQL
2. Why WhisperX for transcription
3. Why sentence-transformers for embeddings
4. Why repository pattern
5. Why in-memory queue vs Celery

### Day 3-4: Deployment & Operations (18 hours)

#### Task 6.3: Docker Configuration (8 hours)
**Files:**
- `Dockerfile` (backend)
- `frontend/Dockerfile`
- `docker-compose.yml`

**Services:**
- backend
- frontend
- postgres
- redis

#### Task 6.4: Deployment Guide (4 hours)
**File:** `docs/DEPLOYMENT.md`

**Contents:**
- Prerequisites
- Environment setup
- Database migration
- Docker deployment
- nginx reverse proxy
- SSL certificates
- Monitoring setup
- Backup procedures

#### Task 6.5: CI/CD Pipeline (6 hours)
**File:** `.github/workflows/ci.yml`

**Steps:**
1. Linting (black, flake8)
2. Type checking (mypy)
3. Run tests
4. Coverage check (>90%)
5. Build Docker images
6. Push to registry

### Day 5: Final Polish (9 hours)

#### Task 6.6: Update CLAUDE.md (3 hours)
**Updates:**
- Phase 13 completion
- Model configuration
- Repository pattern
- Testing status
- Docker deployment

#### Task 6.7: Frontend Improvements (4 hours)
**Tasks:**
- Add error boundaries
- Improve error messages
- Better loading states
- WebSocket reconnection

#### Task 6.8: Create CHANGELOG (2 hours)
**Document:**
- All Phase 13 changes
- Added features
- Changed behavior
- Fixed bugs
- Security updates
- Performance improvements

---

## Success Criteria

### Week 1 ✅
- [ ] All 12 critical items fixed
- [ ] Zero security vulnerabilities
- [ ] No connection leaks
- [ ] No datetime deprecation warnings
- [ ] Pyannote warnings eliminated
- [ ] Integration tests passing

### Week 2 ✅
- [ ] WhisperX 3.7.4
- [ ] Whisper large-v3-turbo
- [ ] Pyannote 3.4.0
- [ ] Model version logging
- [ ] 6x faster transcription
- [ ] Model update config

### Week 3 ✅
- [ ] Zero os.getenv() calls
- [ ] Centralized config
- [ ] Structured logging
- [ ] Request ID tracing

### Week 4 ✅
- [ ] Repository pattern complete
- [ ] Dependency injection
- [ ] Event bus operational
- [ ] SOLID principles

### Week 5 ✅
- [ ] >90% test coverage
- [ ] Error path tests
- [ ] Security tests
- [ ] Performance benchmarks
- [ ] Concurrency tests

### Week 6 ✅
- [ ] API docs complete
- [ ] Docker working
- [ ] CI/CD operational
- [ ] Deployment guide
- [ ] CHANGELOG published

---

## Key Decisions Made

### 1. Zero Tolerance for Critical Items
**Decision:** Week 1 is mandatory, no shortcuts
**Rationale:** Security vulnerabilities and connection leaks pose production risks
**Impact:** Delays feature work but ensures stability

### 2. Whisper large-v3-turbo Over large-v3
**Decision:** Use large-v3-turbo instead of full large-v3
**Rationale:** 6x faster with only ~1% quality difference
**Impact:** Significantly faster transcription for users
**Benchmark Required:** Yes, before production deployment

### 3. Pyannote 3.4.0 Instead of 4.x
**Decision:** Pin to 3.4.0, avoid 4.x upgrade
**Rationale:** 4.x has breaking changes (torchcodec requirement)
**Impact:** Stable, eliminates warnings, avoid migration work

### 4. Repository Pattern Implementation
**Decision:** Full repository pattern despite effort
**Rationale:** Long-term maintainability outweighs short-term cost
**Impact:** 36 hours effort, but cleaner architecture

### 5. Test-First Approach
**Decision:** Write tests before fixes
**Rationale:** Ensures fixes are verified, prevents regressions
**Impact:** Higher upfront time, better quality

### 6. Docker for Deployment
**Decision:** Add Docker support in Phase 13
**Rationale:** Deferred from Phase 16, needed sooner for consistency
**Impact:** Production-ready deployment earlier

---

## Files to Create

### Week 1
- `backend/tests/test_integration/test_full_workflow.py`

### Week 2
- `backend/scripts/check_model_versions.py`

### Week 3
- `backend/logging_config.py`
- `backend/middleware/request_id_middleware.py`

### Week 4
- `backend/repositories/base.py`
- `backend/repositories/conversation_repository.py`
- `backend/repositories/speaker_repository.py`
- `backend/repositories/segment_repository.py`
- `backend/repositories/tag_repository.py`
- `backend/events.py`

### Week 5
- `backend/tests/test_security/` (multiple files)
- `backend/tests/test_performance/` (multiple files)

### Week 6
- `Dockerfile` (backend)
- `frontend/Dockerfile`
- `docker-compose.yml`
- `.github/workflows/ci.yml`
- `docs/DEPLOYMENT.md`
- `docs/adr/` (5 ADR files)
- `CHANGELOG.md`
- `frontend/src/components/ErrorBoundary.jsx`

---

## Files to Modify

### Week 1
- `backend/requirements.txt`
- `backend/queue_worker.py` (lines 193, 216, 276)
- `backend/services/metrics_service.py`
- `backend/summarization.py` (lines 96, 112, 199, 214)
- `backend/middleware/exception_handlers.py` (line 58)
- `backend/database.py` (delete get_db())
- `backend/dependencies.py` (keep get_db())
- `backend/config.py` (add validators)

### Week 2
- `backend/config.py` (add model settings)
- `backend/.env.example` (add model config)
- `backend/transcription.py` (add version logging)
- `backend/main.py` (add update check)
- `backend/.env` (WHISPER_MODEL_SIZE=large-v3-turbo)

### Week 3
- `backend/transcription.py` (lines 14-18, 41)
- `backend/database.py` (line 7)
- `backend/google_drive.py` (lines 21-22)
- `backend/services/conversation_service.py` (line 155)
- `backend/routers/conversations.py` (lines 404-405)
- `backend/routers/search.py` (line 25)
- `backend/queue_worker.py` (extract constants)
- `backend/main.py` (use logging_config)

### Week 4
- All files in `backend/services/` (add repository injection)
- All router files (update service initialization)

### Week 5
- Various test files (expand coverage)

### Week 6
- `CLAUDE.md`
- All router files (add docstrings)

---

## Commands Quick Reference

### Week 1
```bash
# Update dependencies
cd backend
source venv/bin/activate
pip install --upgrade cryptography certifi idna
pip install pyannote.audio==3.4.0
safety check

# Pin dependencies
pip freeze > requirements.txt

# Fix datetime
grep -rn "datetime.utcnow()" backend/

# Verify migrations
alembic upgrade head
alembic history

# Run tests
pytest
```

### Week 2
```bash
# Check model versions
python backend/scripts/check_model_versions.py

# Update WhisperX
pip install whisperx==3.7.4

# Test new model
# Edit .env: WHISPER_MODEL_SIZE=large-v3-turbo
./be_start

# Benchmark
python backend/tests/test_benchmark_models.py
```

### Week 3
```bash
# Verify config migration
grep -r "os.getenv" backend/  # Should be empty except config.py

# Test logging
tail -f backend/logs/app.log
```

### Week 4
```bash
# Run repository tests
pytest backend/tests/test_repositories/

# Run service tests
pytest backend/tests/test_services/
```

### Week 5
```bash
# Run security tests
pytest backend/tests/test_security/

# Run performance benchmarks
pytest backend/tests/test_performance/ --benchmark-only

# Coverage report
pytest --cov=backend --cov-report=html
```

### Week 6
```bash
# Build Docker images
docker-compose build

# Run containers
docker-compose up

# Run CI/CD locally
act -j test  # Requires 'act' tool
```

---

## Risk Register

### High Risks

**Risk:** Model upgrades break existing functionality
**Mitigation:** Benchmark before production, keep fallback config

**Risk:** Repository refactor introduces bugs
**Mitigation:** TDD approach, gradual migration, comprehensive tests

**Risk:** Week 1 takes longer than estimated
**Mitigation:** Week 1 mandatory, adjust Week 2-6 if needed

### Medium Risks

**Risk:** Breaking changes in dependencies
**Mitigation:** Pin versions, test thoroughly, keep backup

**Risk:** Performance degradation from repository pattern
**Mitigation:** Benchmark before/after, optimize queries

---

## Next Steps After Phase 13

**Immediate (Week 7):**
- Production deployment with Docker
- Monitor performance metrics
- User feedback on transcription quality

**Phase 9 (Weeks 8-10):**
- OpenAI retry queue
- Protocol versioning
- Hijack detection
- Input validation

**Phases 10-16:**
- Continue with clean foundation

---

## Notes

- This document is the single source of truth for Phase 13
- Update this document as tasks are completed
- Track blockers and decisions here
- Reference from SESSION-HANDOFF.md

---

**Last Updated:** 2025-01-23
**Next Review:** After Week 1 completion
**Owner:** Development Team
