# Phase 13: Technical Debt Sprint - Quick Start Guide

**Created:** 2025-01-23
**Status:** READY TO EXECUTE
**Duration:** 6 weeks

---

## TL;DR - Start Here

**You are about to execute Phase 13: Technical Debt Sprint**

This is a comprehensive 6-week modernization of the 16-Transcripter codebase that will:
- Fix 87 technical debt items
- Upgrade AI models for 6x faster transcription
- Implement repository pattern and modern architecture
- Achieve >90% test coverage
- Add Docker deployment and CI/CD

**Approach:** Test-First Development (TDD)
**Week 1 Risk Tolerance:** ZERO - All critical items must be fixed

---

## Week 1 Quick Start (CRITICAL FIXES)

### Day 1: Start Here

```bash
# 1. Read the complete plan
cat docs/dev/active/PHASE_13_TECH_DEBT_SPRINT.md

# 2. Read current system state
cat docs/dev/active/SESSION-HANDOFF.md

# 3. Start Task 1.1: Update Security Dependencies
cd backend
source venv/bin/activate

# Install safety check tool
pip install safety

# Update critical dependencies
pip install --upgrade cryptography certifi idna

# Verify no vulnerabilities
safety check

# Expected: "All good! No known security vulnerabilities found."
```

### Day 1-2 Checklist

- [ ] **Task 1.1:** Update cryptography, certifi, idna (4 hours)
- [ ] **Task 1.2:** Pin all dependencies with `==` (2 hours)
- [ ] **Task 1.3:** Fix Pyannote version mismatch - pin to 3.4.0 (1 hour)

**End of Day 1-2:** Run `safety check` - should show ZERO vulnerabilities

---

## Week 2 Quick Start (AI MODEL UPGRADES)

### What You'll Do

1. Create model version checker script
2. Update WhisperX to 3.7.4
3. Upgrade Whisper model to large-v3-turbo (6x faster!)
4. Add model version logging to startup
5. Implement background model update checking

### Expected Outcome

**Before:**
- Transcription speed: ~10 minutes per hour of audio
- WhisperX: 3.3.1
- Pyannote warnings: 11

**After:**
- Transcription speed: ~2 minutes per hour of audio (6x improvement!)
- WhisperX: 3.7.4
- Pyannote warnings: 0
- Model versions logged on startup

---

## Quick Reference

### Complete Plan Location
```
docs/dev/active/PHASE_13_TECH_DEBT_SPRINT.md
```

### Key Files to Modify (Week 1)
```
backend/requirements.txt          - Pin dependencies
backend/queue_worker.py           - Fix datetime.utcnow()
backend/services/metrics_service.py - Fix datetime.utcnow()
backend/summarization.py          - Fix DB session management
backend/middleware/exception_handlers.py - Fix DB session
backend/database.py               - Delete duplicate get_db()
backend/config.py                 - Add env validators
```

### Test Commands
```bash
# Run all tests
cd backend
pytest

# Run with coverage
pytest --cov=backend --cov-report=html

# Check for deprecation warnings
python -W error backend/main.py

# Security scan
safety check
```

---

## Success Criteria Summary

### Week 1 ✅
- [ ] Zero security vulnerabilities
- [ ] All dependencies pinned
- [ ] No datetime deprecation warnings
- [ ] No database connection leaks
- [ ] Pyannote warnings eliminated
- [ ] Integration tests for critical paths

### Week 2 ✅
- [ ] WhisperX 3.7.4
- [ ] Whisper large-v3-turbo
- [ ] 6x faster transcription
- [ ] Model version logging
- [ ] Update check implemented

### Week 3 ✅
- [ ] Zero os.getenv() calls (except config.py)
- [ ] Centralized configuration
- [ ] Structured JSON logging
- [ ] Request ID tracing

### Week 4 ✅
- [ ] Repository pattern implemented
- [ ] Dependency injection throughout
- [ ] Event bus operational
- [ ] SOLID principles followed

### Week 5 ✅
- [ ] >90% test coverage
- [ ] All error paths tested
- [ ] Security tests passing
- [ ] Performance benchmarks established

### Week 6 ✅
- [ ] API documentation complete
- [ ] Docker deployment working
- [ ] CI/CD pipeline operational
- [ ] CHANGELOG published

---

## Emergency Info

### If You Get Stuck

**Read:**
1. `PHASE_13_TECH_DEBT_SPRINT.md` - Complete plan with all details
2. `SESSION-HANDOFF.md` - Current system state
3. `CLAUDE.md` - Development protocols

**Commands:**
```bash
# Verify current state
cd backend
source venv/bin/activate
pip list | grep -E "cryptography|certifi|pyannote|whisperx"

# Check database
sqlite3 /home/ionut/16-transcripter/transcriber-main.db "PRAGMA integrity_check;"

# Run tests
pytest -v

# Check server health
curl http://localhost:8000/health
```

### If Tests Fail

1. Read the test output carefully
2. Check which test failed and why
3. Fix the issue before proceeding
4. Never skip failing tests

### If You Need to Roll Back

```bash
# Dependencies
git checkout backend/requirements.txt
pip install -r backend/requirements.txt

# Code changes
git diff  # Review changes
git checkout <file>  # Restore specific file
```

---

## Important Reminders

1. **Test-First (TDD):** Write tests BEFORE fixes
2. **Zero Tolerance Week 1:** All 12 critical items are mandatory
3. **Benchmark Before Deploying:** Test large-v3-turbo thoroughly
4. **No Shortcuts:** Follow the plan, don't skip steps
5. **Document Decisions:** Update plan with blockers/learnings

---

## At the End of Week 1

You should have:
- ✅ Zero security vulnerabilities
- ✅ All dependencies pinned
- ✅ Clean codebase (no deprecation warnings)
- ✅ Proper database session management
- ✅ Integration tests for critical paths
- ✅ Confidence to proceed to Week 2

**If ANY Week 1 item is incomplete, DO NOT proceed to Week 2.**

---

## Questions?

**Where's the full plan?**
`docs/dev/active/PHASE_13_TECH_DEBT_SPRINT.md`

**What's the current system state?**
`docs/dev/active/SESSION-HANDOFF.md`

**What are the development protocols?**
`CLAUDE.md` in project root

**How do I search past decisions?**
Use episodic memory search: `/episodic-memory:search-conversations`

---

**Last Updated:** 2025-01-23
**Next Review:** After Week 1 completion
