# Test Scripts Documentation

This directory contains scripts for running the test suite with coverage checks, suitable for CI/CD pipelines and local development.

---

## Scripts

### `run_tests.sh` - CI/CD Test Runner

**Purpose:** Comprehensive test runner with coverage requirements for CI/CD pipelines and PR quality gates.

**Features:**
- Runs all tests (unit + integration) or specific subsets
- Enforces 75% minimum coverage threshold on service layer
- Provides verbose diagnostic output on failures
- Color-coded output for easy reading
- Returns proper exit codes for CI/CD integration
- Generates HTML coverage report

**Usage:**
```bash
# Run all tests with coverage (default)
./run_tests.sh

# Run tests without coverage check
./run_tests.sh --no-cov

# Run only unit tests
./run_tests.sh --unit-only

# Run only integration tests
./run_tests.sh --int-only

# Show help
./run_tests.sh --help
```

**Exit Codes:**
- `0` = All tests passed AND coverage >= 75%
- `1` = Tests failed OR coverage < 75%

**Example CI/CD Integration:**

**GitHub Actions:**
```yaml
- name: Run Tests
  run: |
    chmod +x run_tests.sh
    ./run_tests.sh
```

**GitLab CI:**
```yaml
test:
  script:
    - chmod +x run_tests.sh
    - ./run_tests.sh
```

**Jenkins:**
```groovy
stage('Test') {
    steps {
        sh 'chmod +x run_tests.sh'
        sh './run_tests.sh'
    }
}
```

---

## Quick Testing

For quick local testing without full CI/CD output:

```bash
# Run all tests quickly
backend/venv/bin/pytest backend/tests/ -v

# Run with coverage
backend/venv/bin/pytest backend/tests/ --cov=backend/services --cov-report=term-missing

# Run specific test file
backend/venv/bin/pytest backend/tests/test_services/test_file_service.py -v

# Run specific test
backend/venv/bin/pytest backend/tests/test_services/test_file_service.py::TestFileService::test_save_upload_simple -vv

# Run with print statements visible
backend/venv/bin/pytest backend/tests/ -v -s
```

---

## Test Organization

```
backend/tests/
├── conftest.py                    # Shared fixtures and test database setup
├── test_baseline.py               # 4 baseline integration tests
├── test_services/                 # 98 unit tests
│   ├── test_conversation_service.py (21 tests)
│   ├── test_file_service.py         (15 tests)
│   ├── test_segment_service.py      (12 tests)
│   ├── test_speaker_service.py      (16 tests)
│   └── test_tag_service.py          (34 tests)
└── test_integration/              # 37 integration tests
    ├── test_workflows.py              (7 tests)
    ├── test_speaker_operations.py     (7 tests)
    ├── test_tag_operations.py         (11 tests)
    └── test_error_handling.py         (12 tests)
```

**Total: 139 tests**

---

## Coverage Reports

After running `run_tests.sh`, coverage reports are generated:

**Terminal Output:**
- Shows line-by-line coverage with missing lines highlighted
- Displays total coverage percentage
- Pass/fail based on 75% threshold

**HTML Report:**
```bash
# Open in browser
open htmlcov/index.html    # macOS
xdg-open htmlcov/index.html # Linux
start htmlcov/index.html    # Windows
```

The HTML report provides:
- File-by-file coverage breakdown
- Line-by-line highlighting (green = covered, red = missed)
- Branch coverage information
- Sortable columns

---

## Coverage Requirements

**Current Coverage Threshold: 75%**

Coverage is measured for the `backend/services/` directory:
- `conversation_service.py`
- `file_service.py`
- `segment_service.py`
- `speaker_service.py`
- `tag_service.py`

**Why 75%?**
- Balances thoroughness with practicality
- Focuses on critical business logic in services
- Allows for some external API integration code that's harder to test
- Industry standard for good test coverage

**Current Coverage: ~82%**
- ConversationService: 62% (external API integrations not fully tested)
- FileService: 95%
- SegmentService: 100%
- SpeakerService: 100%
- TagService: 93%

---

## Troubleshooting

### Test Failures

**Run specific failing test with full output:**
```bash
backend/venv/bin/pytest backend/tests/path/to/test.py::test_name -vv -s
```

**Run with Python debugger:**
```bash
backend/venv/bin/pytest backend/tests/path/to/test.py::test_name --pdb
```

### Coverage Below Threshold

**Identify low coverage files:**
1. Open `htmlcov/index.html`
2. Sort by coverage percentage
3. Click on files with low coverage
4. Add tests for highlighted red lines

**Quick coverage check for single file:**
```bash
backend/venv/bin/pytest backend/tests/test_services/test_file_service.py \
  --cov=backend/services/file_service --cov-report=term-missing
```

### Virtual Environment Issues

**If pytest is not found:**
```bash
cd backend
source venv/bin/activate  # Linux/macOS
# or
venv\Scripts\activate     # Windows

pip install -r requirements.txt
```

---

## Best Practices

### Writing Tests
1. **Unit tests** go in `test_services/` - test single service methods
2. **Integration tests** go in `test_integration/` - test multi-service workflows
3. Use descriptive test names: `test_merge_two_speakers_with_multiple_segments`
4. Mock external APIs (WhisperX, OpenAI) for speed and reliability
5. Use fixtures for reusable test data

### Running Tests
1. **Before commit:** Run `./run_tests.sh` to ensure all tests pass
2. **During development:** Use quick pytest commands for faster feedback
3. **Before PR:** Ensure coverage >= 75% and all tests pass
4. **In CI/CD:** Let `run_tests.sh` handle everything

### Coverage
1. Aim for 80%+ coverage on new code
2. Don't obsess over 100% - focus on critical paths
3. External API integration code can have lower coverage (use integration tests)
4. Check HTML report regularly to identify gaps

---

## CI/CD Integration Details

### What the Script Checks

1. **All Tests Pass**
   - Unit tests (service layer)
   - Integration tests (workflows)
   - Baseline tests (API endpoints)

2. **Coverage Threshold**
   - Minimum 75% coverage on `backend/services/`
   - Measured line coverage
   - Fails if below threshold

3. **Exit Code**
   - Returns 0 only if both checks pass
   - Returns 1 if either fails

### Output Format

**Success:**
```
================================
  ✓ ALL CHECKS PASSED
================================

✓ All tests passed
✓ Coverage threshold met (82% >= 75%)
```

**Failure:**
```
================================
  ✗ CHECKS FAILED
================================

Failure reasons:
  ✗ Test failures detected
  ✗ Coverage below threshold (72% < 75%)

[Diagnostic information follows...]
```

### Performance

- **Test Execution:** ~7 seconds
- **Coverage Generation:** ~1 second
- **Total Runtime:** ~8 seconds

Fast enough for rapid iteration and CI/CD pipelines.

---

## Customization

### Change Coverage Threshold

Edit `run_tests.sh`:
```bash
COVERAGE_THRESHOLD=80  # Change from 75 to 80
```

### Add Coverage for Additional Directories

Edit `run_tests.sh`:
```bash
PYTEST_ARGS+=(
    "--cov=$SERVICE_DIR"
    "--cov=backend/routers"  # Add routers
    "--cov=backend/models"   # Add models
)
```

### Change Output Format

Modify the color variables in `run_tests.sh`:
```bash
RED='\033[0;31m'
GREEN='\033[0;32m'
# etc.
```

Or disable colors entirely:
```bash
RED=''
GREEN=''
# etc.
```

---

## Questions?

See the main project documentation or contact the development team.
