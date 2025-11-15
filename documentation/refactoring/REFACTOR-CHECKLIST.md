# Backend Refactoring Checklist

Use this checklist to track progress through the refactoring phases.

---

## Pre-Refactoring

- [ ] Read full refactoring plan (`backend-modular-refactor-plan-2025-10-30.md`)
- [ ] Review quick start guide (`REFACTOR-QUICK-START.md`)
- [ ] Backup current state: `git tag pre-refactor-backup`
- [ ] Create feature branch: `git checkout -b refactor/modular-architecture`
- [ ] Verify application works: `./be_start` + manual smoke test
- [ ] Install test dependencies: `pip install pytest pytest-asyncio pytest-cov`

---

## Phase 0: Preparation (2 hours)

### Setup
- [ ] Create directory structure:
  ```bash
  mkdir -p backend/{routers,services,repositories,schemas,utils,middleware,tests}
  touch backend/{routers,services,repositories,schemas,utils,middleware,tests}/__init__.py
  ```

### Testing Infrastructure
- [ ] Create `backend/tests/conftest.py` with test DB fixture
- [ ] Create `backend/tests/test_baseline.py` with existing endpoint tests
- [ ] Run baseline tests: `pytest backend/tests/ -v`
- [ ] All tests pass ✅

### Commit
- [ ] Commit: `git add . && git commit -m "Phase 0: Setup test infrastructure"`

---

## Phase 1: Config & Dependencies (2 hours)

### Configuration
- [ ] Create `backend/config.py` with `Settings` class
- [ ] Move all environment variable access to `config.py`
- [ ] Test config loads: `python -c "from backend.config import settings; print(settings.DATABASE_URL)"`

### Dependencies
- [ ] Create `backend/dependencies.py`
- [ ] Move `get_db()` from `main.py` to `dependencies.py`
- [ ] Add `get_settings()` dependency

### Update main.py
- [ ] Import from `config` and `dependencies`
- [ ] Update CORS middleware to use `settings.CORS_ORIGINS`
- [ ] Update `UPLOAD_DIRECTORY` to use `settings.UPLOAD_DIRECTORY`
- [ ] Remove old `get_db()` definition

### Testing
- [ ] Run tests: `pytest backend/tests/ -v`
- [ ] All tests pass ✅
- [ ] Manual smoke test: Application still works

### Commit
- [ ] Commit: `git add . && git commit -m "Phase 1: Extract config and dependencies"`

---

## Phase 2: Organize Schemas (2 hours) - OPTIONAL

### Create Schema Modules
- [ ] Create `backend/schemas/common.py` - Common schemas
- [ ] Create `backend/schemas/speaker.py` - Speaker schemas
- [ ] Create `backend/schemas/segment.py` - Segment schemas
- [ ] Create `backend/schemas/tag.py` - Tag schemas
- [ ] Create `backend/schemas/conversation.py` - Conversation schemas
- [ ] Create `backend/schemas/__init__.py` - Re-export all schemas

### Update Imports
- [ ] Update `main.py` imports
- [ ] Test imports: `python -c "from backend.schemas import Conversation; print(Conversation)"`

### Testing
- [ ] Run tests: `pytest backend/tests/ -v`
- [ ] All tests pass ✅
- [ ] Verify Pydantic validation still works

### Commit
- [ ] Commit: `git add . && git commit -m "Phase 2: Organize schemas by domain"`

---

## Phase 3: Create Services (6 hours)

### File Service (1 hour)
- [ ] Create `backend/services/file_service.py`
- [ ] Implement `save_upload()` method
- [ ] Implement `delete_file()` method
- [ ] Write unit tests: `backend/tests/test_services/test_file_service.py`
- [ ] Tests pass ✅

### Speaker Service (1 hour)
- [ ] Create `backend/services/speaker_service.py`
- [ ] Implement `rename_speaker()` method
- [ ] Implement `delete_speaker()` method
- [ ] Implement `merge_speakers()` method
- [ ] Implement `get_or_create_speaker()` method
- [ ] Write unit tests: `backend/tests/test_services/test_speaker_service.py`
- [ ] Tests pass ✅

### Segment Service (30 minutes)
- [ ] Create `backend/services/segment_service.py`
- [ ] Implement `reassign_segment()` method
- [ ] Implement `delete_segment()` method
- [ ] Write unit tests: `backend/tests/test_services/test_segment_service.py`
- [ ] Tests pass ✅

### Conversation Service (2.5 hours)
- [ ] Create `backend/services/conversation_service.py`
- [ ] Implement `get_by_id()` method
- [ ] Implement `get_all()` method
- [ ] Implement `create_conversation()` method
- [ ] Implement `process_transcription()` method
- [ ] Implement `generate_title()` method
- [ ] Implement `generate_summary()` method
- [ ] Implement `regenerate_transcription()` method
- [ ] Implement `download_from_url()` method
- [ ] Implement `download_from_youtube()` method
- [ ] Implement `delete_conversation()` method
- [ ] Implement `_get_transcript_text()` helper
- [ ] Write unit tests: `backend/tests/test_services/test_conversation_service.py`
- [ ] Tests pass ✅

### Tag Service (1 hour)
- [ ] Create `backend/services/tag_service.py`
- [ ] Implement `get_all()` method
- [ ] Implement `get_by_id()` method
- [ ] Implement `create_tag()` method
- [ ] Implement `update_tag()` method
- [ ] Implement `delete_tag()` method
- [ ] Implement `assign_tags_to_conversation()` method
- [ ] Implement `remove_tag_from_conversation()` method
- [ ] Implement `get_conversations_by_tag()` method
- [ ] Write unit tests: `backend/tests/test_services/test_tag_service.py`
- [ ] Tests pass ✅

### Testing
- [ ] Run all service tests: `pytest backend/tests/test_services/ -v`
- [ ] All tests pass ✅
- [ ] Check coverage: `pytest backend/tests/test_services/ --cov=backend/services`
- [ ] Coverage > 80% ✅

### Commit
- [ ] Commit: `git add . && git commit -m "Phase 3: Create service layer"`

---

## Phase 4: Create Routers (4 hours)

### Conversations Router (2 hours)
- [ ] Create `backend/routers/conversations.py`
- [ ] Implement `list_conversations()` endpoint
- [ ] Implement `get_conversation()` endpoint
- [ ] Implement `upload_audio()` endpoint
- [ ] Implement `upload_audio_url()` endpoint
- [ ] Implement `upload_youtube()` endpoint
- [ ] Implement `regenerate_transcription()` endpoint
- [ ] Implement `summarize_conversation()` endpoint
- [ ] Implement `regenerate_title()` endpoint
- [ ] Implement `regenerate_summary()` endpoint
- [ ] Implement `delete_conversation()` endpoint
- [ ] Implement `save_to_google_drive()` endpoint
- [ ] Update routes to use services instead of direct DB queries

### Speakers Router (30 minutes)
- [ ] Create `backend/routers/speakers.py`
- [ ] Implement `rename_speaker()` endpoint
- [ ] Implement `delete_speaker()` endpoint
- [ ] Implement `merge_speakers()` endpoint
- [ ] Update routes to use services

### Segments Router (30 minutes)
- [ ] Create `backend/routers/segments.py`
- [ ] Implement `reassign_segment()` endpoint
- [ ] Implement `delete_segment()` endpoint
- [ ] Update routes to use services

### Tags Router (1 hour)
- [ ] Create `backend/routers/tags.py`
- [ ] Implement `get_tags()` endpoint
- [ ] Implement `create_tag()` endpoint
- [ ] Implement `update_tag()` endpoint
- [ ] Implement `delete_tag()` endpoint
- [ ] Implement `get_conversations_by_tag()` endpoint
- [ ] Implement `get_conversation_tags()` endpoint
- [ ] Implement `assign_tags_to_conversation()` endpoint
- [ ] Implement `remove_tag_from_conversation()` endpoint
- [ ] Update routes to use services

### Update main.py
- [ ] Remove all route handlers from `main.py`
- [ ] Import all routers
- [ ] Use `app.include_router()` for each router
- [ ] Keep startup event and root endpoint
- [ ] Verify `main.py` is now ~150 lines

### Testing
- [ ] Run all tests: `pytest backend/tests/ -v`
- [ ] All tests pass ✅
- [ ] Test each router individually:
  - [ ] `curl http://localhost:8000/conversations/`
  - [ ] `curl http://localhost:8000/tags/`
  - [ ] Test upload endpoint
  - [ ] Test speaker operations
  - [ ] Test tag operations
- [ ] Frontend smoke test: Start React app, verify all features work
- [ ] Check API docs: `http://localhost:8000/docs`

### Commit
- [ ] Commit: `git add . && git commit -m "Phase 4: Create routers and update main.py"`

---

## Phase 5: Error Handling (2 hours) - OPTIONAL

### Custom Exceptions
- [ ] Create `backend/utils/exceptions.py`
- [ ] Define `ConversationNotFoundError`
- [ ] Define `SpeakerNotFoundError`
- [ ] Define `TranscriptionError`
- [ ] Define `TagValidationError`

### Error Handler Middleware
- [ ] Create `backend/middleware/error_handler.py`
- [ ] Implement `global_exception_handler()`

### Update main.py
- [ ] Add global exception handler: `app.add_exception_handler()`

### Testing
- [ ] Test error handling: `curl http://localhost:8000/conversations/99999`
- [ ] Verify error responses are consistent
- [ ] All tests pass ✅

### Commit
- [ ] Commit: `git add . && git commit -m "Phase 5: Add error handling middleware"`

---

## Phase 6: Documentation (2 hours) - OPTIONAL

### Code Documentation
- [ ] Add docstrings to all service methods
- [ ] Add docstrings to all route handlers
- [ ] Document complex business logic

### Remove Deprecated Code
- [ ] Remove `POST /conversations/{id}/rename_speaker` (deprecated endpoint)
- [ ] Remove any other deprecated code

### API Documentation
- [ ] Configure OpenAPI tags
- [ ] Add request/response examples
- [ ] Verify docs at `http://localhost:8000/docs`

### Update CLAUDE.md
- [ ] Update architecture section with new structure
- [ ] Update file paths
- [ ] Add service layer documentation

### Testing
- [ ] Final full test suite: `pytest backend/tests/ -v`
- [ ] Check coverage: `pytest backend/tests/ --cov=backend`
- [ ] Coverage > 80% ✅
- [ ] Manual acceptance testing in frontend

### Commit
- [ ] Commit: `git add . && git commit -m "Phase 6: Documentation and cleanup"`

---

## Post-Refactoring

### Final Verification
- [ ] All 24 endpoints work correctly
- [ ] Frontend has zero changes
- [ ] No breaking changes to API contracts
- [ ] Test coverage > 80%
- [ ] No console errors
- [ ] Performance is same or better

### Code Review
- [ ] Review all new code
- [ ] Check for consistent naming
- [ ] Verify error handling
- [ ] Check for code duplication
- [ ] Verify all imports work

### Cleanup
- [ ] Remove any debug logging
- [ ] Remove commented-out code
- [ ] Format code consistently
- [ ] Update .gitignore if needed

### Documentation
- [ ] Update README if needed
- [ ] Update CLAUDE.md
- [ ] Document any new environment variables
- [ ] Update setup instructions

### Merge
- [ ] Create PR: `gh pr create --title "Refactor: Modular backend architecture"`
- [ ] Request code review
- [ ] Address feedback
- [ ] Merge to main
- [ ] Delete feature branch after merge

---

## Success Metrics

Compare before/after:

| Metric | Before | After | Target |
|--------|--------|-------|--------|
| Lines in main.py | 1,274 | _____ | < 200 |
| Number of modules | 6 | _____ | 20+ |
| Test coverage | ~0% | _____% | 80%+ |
| Can test services independently | ❌ | _____ | ✅ |
| Code duplication | High | _____ | Low |

---

## Notes

Use this section to track issues, decisions, and learnings during the refactoring:

```
Date | Phase | Issue/Decision | Resolution
-----|-------|----------------|------------
     |       |                |
     |       |                |
     |       |                |
```

---

## Emergency Contacts

If you get stuck:

1. Check the full plan: `backend-modular-refactor-plan-2025-10-30.md`
2. Check rollback procedures in the full plan
3. Emergency rollback: `git reset --hard pre-refactor-backup`

---

**Last Updated:** [Fill in when starting]
**Completed:** [Fill in when done]
