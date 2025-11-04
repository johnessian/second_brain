# Refactoring Checklist Template

Use this checklist when performing major code refactorings, especially when reorganizing routes, services, or breaking apart monolithic files.

## Pre-Refactoring Phase

### 1. Create Baseline Documentation

- [ ] Run endpoint audit on current code:
  ```bash
  python dev/tools/audit_endpoints.py list backend/ > dev/refactoring_baseline_endpoints.txt
  ```
- [ ] Count total endpoints: `_____`
- [ ] Run full test suite and record results: `_____/_____ tests passing`
- [ ] Record test coverage percentage: `_____%`
- [ ] Create git branch for refactoring:
  ```bash
  git checkout -b refactor/your-refactor-name
  ```

### 2. Identify Scope

- [ ] List files to be modified: `_________________________`
- [ ] List files to be created: `_________________________`
- [ ] Identify endpoint categories (e.g., CRUD, Upload, AI, etc.)
- [ ] Document untested endpoints/features
- [ ] Identify dependencies between components

### 3. Create Refactoring Plan

- [ ] Break refactoring into phases (Phase 1, Phase 2, etc.)
- [ ] Define success criteria for each phase
- [ ] Estimate time for each phase
- [ ] Identify rollback points (commits where code still works)
- [ ] Document the "why" - what problem does this refactoring solve?

## During Refactoring

### Per-Phase Checklist

For each phase of the refactoring:

- [ ] **Before coding:** Clearly document what this phase will do
- [ ] **While coding:** Track endpoints/features being migrated
  - [ ] Endpoint 1: `METHOD /path` - Status: ✅/❌
  - [ ] Endpoint 2: `METHOD /path` - Status: ✅/❌
  - [ ] (Add more as needed)
- [ ] **After coding:** Run tests immediately
  ```bash
  pytest backend/tests/ -v
  ```
- [ ] **Verify:** All tests still passing
- [ ] **Commit:** Create atomic commit with clear message
  ```bash
  git add <files>
  git commit -m "Phase X: <description>"
  ```

### Code Quality Checks

- [ ] No commented-out code left behind
- [ ] No TODO comments without tracking issue
- [ ] Imports cleaned up (no unused imports)
- [ ] File organization follows project patterns
- [ ] Naming conventions followed consistently

## Post-Refactoring Verification

### 1. Automated Verification

- [ ] Run endpoint audit on new code:
  ```bash
  python dev/tools/audit_endpoints.py list backend/ > dev/refactoring_final_endpoints.txt
  ```
- [ ] Compare old vs new endpoints:
  ```bash
  python dev/tools/audit_endpoints.py compare dev/refactoring_baseline_endpoints.txt dev/refactoring_final_endpoints.txt --report
  ```
- [ ] Verify 100% endpoint migration (or document intentional removals)
- [ ] Run full test suite:
  ```bash
  pytest backend/tests/ -v
  ```
- [ ] **CRITICAL:** All tests must pass (____/____passing)
- [ ] Run test coverage report:
  ```bash
  pytest backend/tests/ --cov=backend --cov-report=term-missing
  ```
- [ ] Verify coverage hasn't decreased

### 2. Manual Verification

- [ ] Review git diff for each commit
- [ ] Verify line count changes match expectations
- [ ] Check for accidentally deleted code
- [ ] Verify imports are correct in all files
- [ ] Check that all routers are registered in main.py

### 3. Integration Testing

- [ ] Start backend server:
  ```bash
  ./be_start
  ```
- [ ] Start frontend (if applicable):
  ```bash
  cd frontend && npm start
  ```
- [ ] Manually test each major feature:
  - [ ] Feature 1: _____________________ - Status: ✅/❌
  - [ ] Feature 2: _____________________ - Status: ✅/❌
  - [ ] Feature 3: _____________________ - Status: ✅/❌
- [ ] Check browser console for errors
- [ ] Check backend logs for errors

### 4. Documentation Updates

- [ ] Update CLAUDE.md with new architecture
- [ ] Update API endpoint documentation
- [ ] Update README if commands changed
- [ ] Document any breaking changes
- [ ] Update architecture diagrams (if applicable)
- [ ] Create/update handoff documentation

### 5. Code Review Preparation

- [ ] Squash/rebase commits if needed
- [ ] Write comprehensive commit messages
- [ ] Prepare PR description with:
  - [ ] What was refactored and why
  - [ ] Before/after comparison
  - [ ] Test results
  - [ ] Migration verification
  - [ ] Breaking changes (if any)
  - [ ] Screenshots/demos (if UI affected)

## Post-Merge Monitoring

- [ ] Monitor logs for new errors
- [ ] Check performance metrics
- [ ] Get user feedback
- [ ] Document any issues discovered
- [ ] Create issues for follow-up work

---

## Lessons Learned

After completing the refactoring, document lessons learned:

### What Went Well
-

### What Could Be Improved
-

### Recommendations for Next Time
-

---

## Example Usage

```bash
# 1. Before starting
python dev/tools/audit_endpoints.py list backend/main.py > old_endpoints.txt

# 2. After refactoring
python dev/tools/audit_endpoints.py list backend/routers/ > new_endpoints.txt

# 3. Compare
python dev/tools/audit_endpoints.py compare old_endpoints.txt new_endpoints.txt --report

# Expected output:
# ✅ MIGRATED (24 endpoints): [list]
# ❌ MISSING IN NEW CODE (0 endpoints): [empty]
# ➕ ADDED IN NEW CODE (0 endpoints): [empty]
# ✅ All endpoints accounted for!
```

---

**Template Version:** 1.0
**Last Updated:** 2025-11-04
**Created After:** Google Drive endpoint omission incident
