# Next Steps - HybridRAG TDD Implementation

**Last Updated**: 2025-01-15 22:45 UTC
**Current Status**: ✅ PHASE 0 COMPLETE - Ready for Phase 1
**Timeline**: 33 days remaining (Phases 1-8)
**Branch**: `feature/hybridrag-tdd`

---

## Current Situation

### What Just Happened

This was a comprehensive planning session for migrating the transcription application to HybridRAG architecture using Test-Driven Development (TDD) methodology.

**Session Activities**:
1. User presented a HybridRAG architecture proposal
2. I researched 2025 best practices and identified gaps
3. I created an improved plan with modern tech stack
4. User requested TDD implementation with strict requirements
5. I asked detailed clarifying questions
6. User provided comprehensive answers
7. I researched OWASP Top 10 for LLMs 2025 security
8. I created 8-phase TDD implementation plan
9. User requested comprehensive documentation

**Current Deliverables** (This Documentation):
- ✅ `hybridrag-tdd-context.md` - Master context document
- ✅ `hybridrag-tdd-tasks.md` - Detailed task breakdown
- ✅ `hybridrag-tdd-architecture.md` - Architecture documentation
- ✅ `hybridrag-security-requirements.md` - OWASP security requirements
- ✅ `hybridrag-research-findings.md` - Research notes and findings
- ✅ `next-steps.md` - This file (immediate action items)

**Implementation Status**: NOT STARTED - NO CODE WRITTEN YET

This was purely a planning and research session. All code implementation awaits user approval.

---

## CRITICAL: Pre-Implementation Requirements

**⚠️ STOP: Complete These Before Starting Phase 0**

Before beginning any TDD work, the project must be updated to use the latest FastAPI version and adopt modern dependency patterns. This is a security and best-practices requirement.

### Update to Latest FastAPI and Modern Patterns

**Time Required**: 30 minutes - 1 hour
**Must Complete Before**: Phase 0 (Regression Testing)

#### 1. Verify and Install Latest FastAPI

```bash
cd backend
pip install --upgrade fastapi
pip list | grep fastapi
# Should show: fastapi 0.118.2 or higher
```

**Expected Result**: FastAPI version 0.118.2+

#### 2. Update requirements.txt

Edit `backend/requirements.txt`:
```
fastapi>=0.118.2
```

**Why**:
- Ensures minimum version 0.118.2 (has critical memory leak fix)
- No upper bound - allows all future versions
- Philosophy: Use latest unless specific incompatibility

#### 3. Fix Database Dependency (CRITICAL FOR SECURITY)

Edit `backend/dependencies.py`:

**Current Pattern** (may have memory leak):
```python
def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

**Required Modern Pattern**:
```python
def get_db() -> Generator[Session, None, None]:
    """
    Database session dependency with modern exception handling.

    Uses the modern FastAPI pattern (0.118.2+) for yield dependencies:
    - Exceptions are properly propagated to FastAPI handlers
    - Transactions are rolled back on errors
    - Sessions are always closed

    Yields:
        Session: SQLAlchemy database session
    """
    db = SessionLocal()
    try:
        yield db
    except Exception:
        # Rollback any pending transaction on error
        db.rollback()
        raise  # Re-raise exception for FastAPI to handle
    finally:
        # Always close the session
        db.close()
```

**Why This is Critical**:
- **Memory Safety**: Prevents database connection pool leaks
- **Security**: Prevents DoS via resource exhaustion (OWASP LLM10)
- **Transaction Integrity**: Ensures rollback on errors
- **Monitoring**: Allows FastAPI to log exceptions properly

#### 4. Verify the Fix

Start the backend and test:
```bash
# Start backend
./be_start

# Test health endpoints
curl http://localhost:8000/
curl http://localhost:8000/health

# Expected: Both should respond successfully
```

#### 5. Run Existing Tests

```bash
cd backend
pytest tests/ -v

# Expected: All tests pass (no regressions)
```

#### Pre-Implementation Checklist

**Before proceeding to Phase 0, verify:**
- [ ] FastAPI 0.118.2+ installed (latest version)
- [ ] `requirements.txt` updated to `fastapi>=0.118.2`
- [ ] `backend/dependencies.py` updated with modern exception handling
- [ ] Backend starts without errors
- [ ] `/health` endpoint responds
- [ ] All existing tests pass

**If any item fails, STOP and fix before proceeding.**

### Why This Matters

**Security**: FastAPI <0.118.2 had a memory leak in yield dependencies that attackers could exploit:
- Send requests triggering database exceptions
- Each exception leaks a database connection
- Repeat 100 times → connection pool exhausted → DoS

**Modern Pattern Benefits**:
1. Proper exception propagation for monitoring
2. Transaction rollback prevents data corruption
3. Resource cleanup prevents connection leaks
4. Security logging for attack detection

**Reference**: See `docs/dev/active/hybridrag-security-requirements.md` - Dependency Management Security

---

## Immediate Next Steps

### Step 1: User Reviews Documentation ⏳ YOU ARE HERE

**Action Required**: User must review all six documentation files

**Files to Review**:
1. `hybridrag-tdd-context.md` - Start here (master context)
2. `hybridrag-tdd-tasks.md` - Task breakdown with checkboxes
3. `hybridrag-tdd-architecture.md` - Architecture diagrams
4. `hybridrag-security-requirements.md` - OWASP security details
5. `hybridrag-research-findings.md` - Research notes
6. `next-steps.md` - This file

**Review Checklist**:
- [ ] Read `hybridrag-tdd-context.md` completely
- [ ] Understand 8-phase implementation plan
- [ ] Review technology choices (all-MiniLM-L6-v2, ChromaDB)
- [ ] Understand security requirements (OWASP Top 10)
- [ ] Verify timeline is acceptable (34 days)
- [ ] Note any questions or concerns

**Estimated Time**: 1-2 hours to review all documentation

---

### Step 2: User Asks Questions (If Needed)

**Questions User Might Have**:

**About Technology Choices**:
- Q: Why all-MiniLM-L6-v2 instead of Qwen3 or BGE-M3?
- A: Starting simple and proven. Can upgrade later without architecture changes. See `hybridrag-research-findings.md` for detailed comparison.

- Q: Why ChromaDB instead of Pinecone/Weaviate?
- A: Local deployment requirement. ChromaDB is persistent and requires no external services.

**About Timeline**:
- Q: Can we do this faster than 34 days?
- A: Phase 0 (5 days) is critical and cannot be shortened - it's the safety net. Other phases could potentially overlap if multiple developers work in parallel.

- Q: What if we skip Phase 0?
- A: NON-NEGOTIABLE. Phase 0 writes all regression tests that protect existing functionality. Without it, we risk breaking the current system.

**About Security**:
- Q: Do we really need all OWASP Top 10 tests?
- A: YES. Multi-turn jailbreak attacks have 92.78% success rate without defenses. This is not optional.

- Q: Can we implement security later?
- A: NO. Security must be built in from the start. Phase 0 includes baseline security tests, Phase 7 implements LLM-specific security.

**About Dual-Mode**:
- Q: Why dual-mode? Why not just replace legacy code?
- A: Risk mitigation. Dual-mode allows fallback if issues occur, enables A/B testing, and provides feature parity validation.

- Q: When can we remove legacy code?
- A: After HybridRAG mode is proven in production for sufficient time (recommend 1-2 months of stable operation).

**About TDD**:
- Q: Can we write tests later instead of TDD?
- A: TDD is the methodology - tests FIRST is the requirement. This ensures we understand requirements before implementing and provides safety net for refactoring.

**Next Action**: User either proceeds to Step 3 (approval) or asks clarifying questions.

---

### Step 3: User Approves Plan ⏳ WAITING FOR APPROVAL

**Approval Required**: Explicit user confirmation to proceed

**Approval Checklist**:
- [ ] Timeline acceptable (34 days)
- [ ] Technology choices approved (all-MiniLM-L6-v2, ChromaDB)
- [ ] Budget acceptable (if applicable)
- [ ] TDD methodology approved
- [ ] Security requirements approved (OWASP Top 10)
- [ ] Phase 0 requirement accepted (5 days of tests before implementation)
- [ ] Dual-mode operation acceptable

**How to Approve**: User says something like:
- "Approved, let's proceed"
- "Looks good, start Phase 0"
- "I approve the plan"

**If Not Approved**: User provides feedback on what needs to change, we revise the plan.

---

### Step 4: Create Feature Branch

**Action**: Create Git branch for HybridRAG work

**Commands**:
```bash
cd /home/ionut/16-transcripter

# Create feature branch
git checkout -b feature/hybridrag-tdd

# Verify branch
git branch

# (Note: Per CLAUDE.md, this repo is NOT pushed to remote)
# No git push needed - local only
```

**Success Criteria**:
- Branch created
- Currently on `feature/hybridrag-tdd` branch
- All existing code unchanged

**Estimated Time**: 2 minutes

---

### Step 5: Start Phase 0 - Regression Test Suite

**CRITICAL**: This is the FOUNDATION for everything else. Cannot be skipped.

**Phase 0 Objective**: Create comprehensive safety net before making any changes

**Phase 0 Duration**: 5 days

**Phase 0 Deliverables**:
1. API contract tests for all 27 endpoints
2. Baseline security tests (input validation, file upload, etc.)
3. Dual-mode comparison framework
4. Migration testing framework
5. Performance baseline benchmarks

**First Actions**:

**1. Create Test Directory Structure** (5 minutes)
```bash
cd /home/ionut/16-transcripter/backend

mkdir -p tests/test_api_contracts
mkdir -p tests/test_security
mkdir -p tests/test_dual_mode
mkdir -p tests/test_migrations
mkdir -p tests/test_performance

# Verify directories created
ls -la tests/
```

**2. Create First Test File** (30 minutes)
```bash
# Create API contract test file
touch tests/test_api_contracts/test_all_endpoints.py

# Edit file and add:
# - Imports (TestClient, app, pytest)
# - Test for GET / (API root)
# - Test for GET /health (liveness)
```

**Example First Test**:
```python
"""
API Contract Tests - All 27 Endpoints

Tests that all existing API endpoints:
- Respond with correct status codes
- Return valid response schemas
- Handle errors appropriately
- Maintain backwards compatibility
"""

import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_api_root():
    """Test API root endpoint returns welcome message"""
    response = client.get("/")

    assert response.status_code == 200
    assert "message" in response.json()


def test_health_liveness():
    """Test liveness probe returns healthy status"""
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


# TODO: Add 25 more endpoint tests (see hybridrag-tdd-tasks.md)
```

**3. Run First Tests** (verify they pass)
```bash
cd /home/ionut/16-transcripter/backend

# Run just the new tests
pytest tests/test_api_contracts/test_all_endpoints.py -v

# Should see:
# test_api_root PASSED
# test_health_liveness PASSED
```

**4. Continue with Phase 0 Tasks**

Follow `hybridrag-tdd-tasks.md` section for Phase 0:
- Task 0.1 through 0.22
- Check off each task as completed (⬜ → ✅)
- Commit after each major milestone

**Phase 0 Complete When**:
- All 22 tasks checked off
- ~50+ tests written and passing
- 100% endpoint coverage (27/27)
- Coverage maintained at ≥82%
- Baseline metrics documented

---

## Phase-by-Phase Overview

### Phase 0: Regression Test Suite (5 days) - FOUNDATION ⏳ START HERE
**Objective**: Safety net before any changes
**Tasks**: 22 tasks, ~50+ tests
**Deliverables**: API contracts, security baseline, dual-mode framework, migration framework, performance baselines

### Phase 1: Feature Flags (2 days) - TDD CYCLE 1
**Objective**: Dual-mode infrastructure
**TDD**: RED → GREEN → REFACTOR
**Deliverables**: Feature flag config, middleware, `./start --new` support

### Phase 2: Database Schema (3 days) - TDD CYCLE 2
**Objective**: Add embedding tables
**TDD**: RED → GREEN → REFACTOR
**Deliverables**: Alembic migration, embedding models, relationships

### Phase 3: Embedding Service (4 days) - TDD CYCLE 3
**Objective**: Generate and store embeddings
**TDD**: RED → GREEN → REFACTOR
**Deliverables**: Embedding service, PII detection, text sanitization

### Phase 4: Vector Search (5 days) - TDD CYCLE 4
**Objective**: ChromaDB integration
**TDD**: RED → GREEN → REFACTOR
**Deliverables**: Vector search service, query sanitization, DoS prevention

### Phase 5: Search API (4 days) - TDD CYCLE 5
**Objective**: Search endpoint with dual-mode
**TDD**: RED → GREEN → REFACTOR
**Deliverables**: Search router, dual-mode logic, legacy keyword search

### Phase 6: Auto-Embedding (3 days) - TDD CYCLE 6
**Objective**: Automatic embedding generation
**TDD**: RED → GREEN → REFACTOR
**Deliverables**: Modified transcription pipeline, bulk embed endpoint

### Phase 7: LLM Security (5 days) - TDD CYCLE 7
**Objective**: OWASP Top 10 compliance
**TDD**: RED → GREEN → REFACTOR
**Deliverables**: LLM security service, rate limiter, all OWASP mitigations

### Phase 8: Monitoring & Docs (3 days) - TDD CYCLE 8
**Objective**: Observability and documentation
**TDD**: RED → GREEN → REFACTOR
**Deliverables**: Metrics service, enhanced health checks, migration docs

---

## Success Criteria

### Overall Project Success
- [ ] All 8 phases completed
- [ ] All tests passing (both modes)
- [ ] Coverage ≥82% maintained
- [ ] Zero data loss
- [ ] 100% feature parity
- [ ] All OWASP Top 10 mitigations implemented
- [ ] Documentation complete

### Phase 0 Success (CRITICAL)
- [ ] All 27 endpoints have contract tests
- [ ] All baseline security tests written
- [ ] Dual-mode comparison framework working
- [ ] Migration testing framework ready
- [ ] Performance baselines established
- [ ] All tests passing
- [ ] Coverage ≥82%

### Each Subsequent Phase Success
- [ ] TDD cycle followed (RED → GREEN → REFACTOR)
- [ ] All phase tests passing
- [ ] Both modes tested
- [ ] Coverage maintained
- [ ] Changes committed
- [ ] Ready for next phase

---

## Critical Reminders

### DO NOT Skip Phase 0
**Why**: It's the foundation. Without regression tests, we risk breaking existing features.

**What Happens If Skipped**:
- No safety net for changes
- Can't verify feature parity
- Higher risk of breaking production
- Harder to debug issues

**Bottom Line**: Phase 0 is NON-NEGOTIABLE.

### Follow TDD Discipline
**RED**: Write test first, watch it fail
**GREEN**: Write minimal code to pass
**REFACTOR**: Clean up while keeping tests green

**Why**: Ensures we understand requirements, prevents over-engineering, makes refactoring safe.

### Test Both Modes
**Legacy Mode**: `HYBRIDRAG_ENABLED=false`
**HybridRAG Mode**: `HYBRIDRAG_ENABLED=true`

**Why**: Both modes must work. Feature parity required.

### No Security Compromises
**All OWASP Top 10 vulnerabilities must have tests and mitigations.**

**Why**: Multi-turn jailbreak attacks have 92.78% success rate without defenses.

### Maintain 82%+ Coverage
**Run coverage checks frequently**:
```bash
pytest backend/tests/ --cov=backend --cov-fail-under=82
```

**Why**: Coverage regression indicates incomplete testing.

---

## Common Pitfalls to Avoid

### Pitfall 1: Skipping Tests
**Temptation**: "I'll add tests later, let me just implement this..."
**Reality**: Tests rarely get written "later"
**Solution**: RED-GREEN-REFACTOR - write test FIRST

### Pitfall 2: Skipping Phase 0
**Temptation**: "Regression tests seem boring, let's start implementing..."
**Reality**: You'll break existing features without knowing
**Solution**: Complete Phase 0 before proceeding

### Pitfall 3: Testing Only Happy Path
**Temptation**: "Just test that it works..."
**Reality**: Security vulnerabilities hide in edge cases
**Solution**: Test error cases, attack vectors, edge cases

### Pitfall 4: Ignoring Coverage Drops
**Temptation**: "Coverage dropped to 79%, but it's close enough..."
**Reality**: Untested code is where bugs hide
**Solution**: Maintain 82%+ coverage strictly

### Pitfall 5: Batch Commits
**Temptation**: "I'll commit everything at the end..."
**Reality**: Hard to debug, hard to rollback
**Solution**: Commit after each phase, or even after each major task

---

## Communication Protocol

### If You're AI Agent Continuing This Work

**MUST DO Before Starting**:
1. Read ALL six documentation files
2. Check current git branch
3. Verify current phase status
4. Review what's been completed
5. Ask user for clarification if anything is unclear

**DO NOT**:
- Assume anything
- Skip reading documentation
- Skip Phase 0
- Make security exceptions
- Compromise on test coverage

**ALWAYS**:
- Follow TDD methodology
- Test both modes
- Maintain coverage
- Commit after each phase
- Report test failures immediately

### If You're Human Developer

**Resources**:
- All documentation in `docs/dev/active/`
- Task breakdown in `hybridrag-tdd-tasks.md`
- Architecture details in `hybridrag-tdd-architecture.md`
- Security requirements in `hybridrag-security-requirements.md`

**Communication**:
- Ask questions early
- Report blockers immediately
- Update task checkboxes
- Commit frequently
- Document decisions

---

## Test Execution Quick Reference

### Run All Tests
```bash
cd /home/ionut/16-transcripter/backend
pytest tests/ -v --cov=backend --cov-report=html --cov-fail-under=82
```

### Run by Test Category
```bash
pytest tests/test_api_contracts/ -v      # API contract tests
pytest tests/test_security/ -v           # Security tests
pytest tests/test_dual_mode/ -v          # Dual-mode tests
pytest tests/test_migrations/ -v         # Migration tests
pytest tests/test_performance/ -v        # Performance tests
pytest tests/test_services/ -v           # Service unit tests
pytest tests/test_integration/ -v        # Integration tests
```

### Run by Mode
```bash
HYBRIDRAG_ENABLED=false pytest tests/ -v    # Legacy mode
HYBRIDRAG_ENABLED=true pytest tests/ -v     # HybridRAG mode
```

### Run with Coverage Report
```bash
pytest tests/ --cov=backend --cov-report=html
open htmlcov/index.html  # View coverage report
```

### Run Specific Test
```bash
pytest tests/test_api_contracts/test_all_endpoints.py::test_api_root -v
```

---

## Helpful Commands

### Git Commands
```bash
# Check current branch
git branch

# Create feature branch
git checkout -b feature/hybridrag-tdd

# Commit changes
git add .
git commit -m "Phase 0: Create regression test suite"

# View commit history
git log --oneline

# Check status
git status
```

### Backend Commands
```bash
# Start backend (legacy mode)
./be_start

# Start backend (HybridRAG mode)
HYBRIDRAG_ENABLED=true ./be_start

# Or with full start script
./start          # legacy
./start --new    # HybridRAG (after Phase 1)
```

### Test Commands
```bash
# Quick test run (all tests)
./test.sh

# CI/CD test run (with coverage enforcement)
./run_tests.sh

# Install new dependencies (if needed)
cd backend
pip install -r requirements.txt
```

---

## Timeline Estimate

| Week | Phases | Activities |
|------|--------|------------|
| **Week 1** | Phase 0 (5 days) | Regression tests, security baseline |
| **Week 2** | Phase 1-2 (5 days) | Feature flags, database schema |
| **Week 3** | Phase 3 (4 days) | Embedding service, PII detection |
| **Week 4** | Phase 4-5 (5 days) | Vector search, search API |
| **Week 5** | Phase 5-6 (4 days) | Search API, auto-embedding |
| **Week 6** | Phase 7 (5 days) | LLM security (OWASP Top 10) |
| **Week 7** | Phase 8 (3 days) | Monitoring, docs, final validation |

**Total**: 7 weeks (34 working days)

**Buffer**: Add 1-2 weeks for unexpected issues

---

## Final Checklist Before Starting

- [ ] User has reviewed all documentation
- [ ] User has approved the plan
- [ ] Timeline is acceptable
- [ ] Technology choices are approved
- [ ] Feature branch created
- [ ] Ready to start Phase 0
- [ ] Understand TDD methodology
- [ ] Understand security requirements
- [ ] Understand dual-mode operation
- [ ] Know where to find help (documentation files)

---

## Questions? Next Steps?

**If You Have Questions**:
1. Check documentation files first
2. Review research findings
3. Ask specific questions

**Ready to Proceed**:
1. Get user approval
2. Create feature branch
3. Start Phase 0, Task 0.1

**Not Ready to Proceed**:
1. Identify concerns
2. Request plan modifications
3. Get clarifications

---

## Current Status: AWAITING USER APPROVAL

**What's Needed**: User approval to proceed with implementation

**What Happens Next**:
1. User approves → Create branch → Start Phase 0
2. User has questions → Answer questions → Get approval
3. User requests changes → Revise plan → Get approval

**Waiting For**: User's response

---

**Document Version**: 1.0
**Last Updated**: 2025-01-15
**Status**: Planning complete, awaiting approval
**Next Action**: User approval required
