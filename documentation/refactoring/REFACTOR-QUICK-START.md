# Backend Refactoring - Quick Start Guide

**Full Plan:** See `backend-modular-refactor-plan-2025-10-30.md` for complete details.

---

## TL;DR

Transform monolithic 1,274-line `main.py` into modular architecture with:
- Routers (route definitions)
- Services (business logic)
- Organized schemas
- Centralized config

**Time:** 20 hours total (12 hours minimum viable)
**Risk:** Low (with proper testing)

---

## Before You Start

```bash
# 1. Create backup
git tag pre-refactor-backup
git checkout -b refactor/modular-architecture

# 2. Install test dependencies
pip install pytest pytest-asyncio pytest-cov

# 3. Verify current state works
./be_start
curl http://localhost:8000/conversations/
```

---

## Phase Summary

### Phase 0: Preparation (2h) ✅ Required
- Create test infrastructure
- Write baseline integration tests
- Create directory structure

### Phase 1: Config & Dependencies (2h) ✅ Required
- Extract environment variables to `config.py`
- Create `dependencies.py`
- Update imports

### Phase 2: Organize Schemas (2h) ⚠️ Optional
- Split `schemas.py` into domain files
- Maintain backward compatibility

### Phase 3: Create Services (6h) ✅ Required
- Extract business logic from route handlers
- Create service classes:
  - `ConversationService` (complex, ~300 lines)
  - `SpeakerService` (~150 lines)
  - `SegmentService` (~100 lines)
  - `TagService` (~200 lines)
  - `FileService` (~80 lines)

### Phase 4: Create Routers (4h) ✅ Required
- Move route definitions to domain routers
- Update `main.py` to ~150 lines
- Include all routers

### Phase 5: Error Handling (2h) ⚠️ Optional
- Custom exceptions
- Global error handler middleware

### Phase 6: Documentation (2h) ⚠️ Optional
- Add docstrings
- Update CLAUDE.md
- Remove deprecated code

---

## Quick Commands

```bash
# Run tests after each phase
pytest backend/tests/ -v

# Check test coverage
pytest backend/tests/ --cov=backend

# Emergency rollback
git reset --hard pre-refactor-backup

# Start server
./be_start
```

---

## Target Directory Structure

```
backend/
├── main.py                  # ~150 lines (was 1,274)
├── config.py                # NEW - Settings
├── dependencies.py          # NEW - DI
│
├── routers/                 # NEW - Route definitions
│   ├── conversations.py
│   ├── speakers.py
│   ├── segments.py
│   └── tags.py
│
├── services/                # NEW - Business logic
│   ├── conversation_service.py
│   ├── speaker_service.py
│   ├── segment_service.py
│   ├── tag_service.py
│   └── file_service.py
│
├── schemas/                 # REFACTORED - Split by domain
│   ├── conversation.py
│   ├── speaker.py
│   ├── segment.py
│   └── tag.py
│
├── models.py                # KEEP AS-IS
├── database.py              # KEEP AS-IS
├── transcription.py         # KEEP AS-IS
├── summarization.py         # KEEP AS-IS
└── google_drive.py          # KEEP AS-IS
```

---

## What NOT to Change

- Database schema (no migrations needed)
- API endpoints (same URLs, same responses)
- Frontend code (zero changes required)
- External integrations (transcription.py, summarization.py, google_drive.py)

---

## Success Criteria

- [ ] All existing tests pass
- [ ] Frontend works without changes
- [ ] main.py reduced to < 200 lines
- [ ] All 24 endpoints work identically
- [ ] No duplicate code
- [ ] Services are testable in isolation

---

## When to Stop and Rollback

**Stop if:**
- Tests fail and you can't fix within 30 minutes
- Frontend breaks and you can't identify cause
- Import errors cascade across multiple files
- Database queries stop working

**Rollback:**
```bash
git reset --hard pre-refactor-backup
rm -rf backend/{routers,services,utils,middleware}
./be_start
```

---

## Minimal Viable Refactor (12 hours)

If time is limited, do only:

1. **Phase 0**: Preparation (2h)
2. **Phase 1**: Config & Dependencies (2h)
3. **Phase 3**: Create Services (6h)
4. **Phase 4**: Create Routers (4h)

Skip:
- Phase 2 (schemas can stay monolithic)
- Phase 5 (error handling can be added later)
- Phase 6 (documentation can be added later)

This still gives you:
- Testable business logic in services
- Organized route handlers in routers
- Reduced main.py from 1,274 to ~200 lines
- Foundation for future improvements

---

## Questions?

Refer to the full plan: `backend-modular-refactor-plan-2025-10-30.md`

Key sections:
- **Phase-by-Phase Details**: Complete code examples for each phase
- **Risk Assessment**: What could go wrong and how to prevent it
- **Testing Strategy**: How to test at each step
- **Rollback Procedures**: Detailed rollback for each phase
