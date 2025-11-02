#!/bin/bash
#
# Test Runner Script for CI/CD Pipeline
#
# This script runs all unit and integration tests with coverage requirements.
# Exit codes:
#   0 = All tests passed AND coverage >= 75%
#   1 = Tests failed OR coverage < 75%
#
# Usage:
#   ./run_tests.sh              # Run all tests with coverage check
#   ./run_tests.sh --no-cov     # Run all tests without coverage check
#   ./run_tests.sh --unit-only  # Run only unit tests
#   ./run_tests.sh --int-only   # Run only integration tests
#

set -e  # Exit on error (we'll handle test failures explicitly)

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color
BOLD='\033[1m'

# Configuration
COVERAGE_THRESHOLD=75
VENV_PYTHON="backend/venv/bin/python"
PYTEST="backend/venv/bin/pytest"
TEST_DIR="backend/tests"
SERVICE_DIR="backend/services"

# Parse command line arguments
RUN_COVERAGE=true
TEST_SCOPE="all"

for arg in "$@"; do
    case $arg in
        --no-cov)
            RUN_COVERAGE=false
            shift
            ;;
        --unit-only)
            TEST_SCOPE="unit"
            shift
            ;;
        --int-only)
            TEST_SCOPE="integration"
            shift
            ;;
        --help|-h)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --no-cov       Run tests without coverage check"
            echo "  --unit-only    Run only unit tests (service + baseline)"
            echo "  --int-only     Run only integration tests"
            echo "  --help, -h     Show this help message"
            echo ""
            echo "Exit codes:"
            echo "  0 = All tests passed AND coverage >= ${COVERAGE_THRESHOLD}%"
            echo "  1 = Tests failed OR coverage < ${COVERAGE_THRESHOLD}%"
            exit 0
            ;;
        *)
            echo -e "${RED}Unknown option: $arg${NC}"
            echo "Use --help for usage information"
            exit 1
            ;;
    esac
done

# Print header
echo -e "${BOLD}================================${NC}"
echo -e "${BOLD}  Test Suite Runner${NC}"
echo -e "${BOLD}================================${NC}"
echo ""
echo -e "${BLUE}Configuration:${NC}"
echo -e "  Test Scope:          ${TEST_SCOPE}"
echo -e "  Coverage Check:      ${RUN_COVERAGE}"
echo -e "  Coverage Threshold:  ${COVERAGE_THRESHOLD}%"
echo -e "  Test Directory:      ${TEST_DIR}"
echo ""

# Check if virtual environment exists
if [ ! -f "$PYTEST" ]; then
    echo -e "${RED}ERROR: pytest not found at $PYTEST${NC}"
    echo -e "${YELLOW}Please ensure virtual environment is set up:${NC}"
    echo -e "  cd backend"
    echo -e "  python -m venv venv"
    echo -e "  source venv/bin/activate"
    echo -e "  pip install -r requirements.txt"
    exit 1
fi

# Determine which tests to run
case $TEST_SCOPE in
    unit)
        TEST_PATHS="$TEST_DIR/test_baseline.py $TEST_DIR/test_services/"
        TEST_DESC="Unit Tests (Baseline + Services)"
        ;;
    integration)
        TEST_PATHS="$TEST_DIR/test_integration/"
        TEST_DESC="Integration Tests"
        ;;
    all)
        TEST_PATHS="$TEST_DIR/"
        TEST_DESC="All Tests"
        ;;
esac

echo -e "${BLUE}Running:${NC} ${TEST_DESC}"
echo ""

# Build pytest command
PYTEST_ARGS=(
    "-v"                    # Verbose output
    "--tb=short"           # Short traceback format
    "--color=yes"          # Colored output
    "-ra"                  # Show summary of all test outcomes
)

if [ "$RUN_COVERAGE" = true ]; then
    PYTEST_ARGS+=(
        "--cov=$SERVICE_DIR"                    # Coverage for services
        "--cov-report=term-missing"             # Show missing lines
        "--cov-report=html:htmlcov"             # HTML report
        "--cov-fail-under=$COVERAGE_THRESHOLD"  # Fail if coverage below threshold
    )
fi

# Add test paths
PYTEST_ARGS+=($TEST_PATHS)

# Run tests
echo -e "${BOLD}Running tests...${NC}"
echo ""

# Capture both stdout and exit code
set +e  # Don't exit on error, we want to handle it
TEST_OUTPUT=$("$PYTEST" "${PYTEST_ARGS[@]}" 2>&1)
TEST_EXIT_CODE=$?
set -e

# Display test output
echo "$TEST_OUTPUT"
echo ""

# Parse test results from output
PASSED_COUNT=$(echo "$TEST_OUTPUT" | grep -oP '\d+(?= passed)' | tail -1 || echo "0")
FAILED_COUNT=$(echo "$TEST_OUTPUT" | grep -oP '\d+(?= failed)' | tail -1 || echo "0")
ERROR_COUNT=$(echo "$TEST_OUTPUT" | grep -oP '\d+(?= error)' | tail -1 || echo "0")
WARNING_COUNT=$(echo "$TEST_OUTPUT" | grep -oP '\d+(?= warning)' | tail -1 || echo "0")

# Extract coverage percentage if coverage was run
COVERAGE_PCT=""
if [ "$RUN_COVERAGE" = true ]; then
    COVERAGE_PCT=$(echo "$TEST_OUTPUT" | grep -oP 'TOTAL.*?\K\d+(?=%)' | tail -1 || echo "")
fi

# Print summary
echo -e "${BOLD}================================${NC}"
echo -e "${BOLD}  Test Results Summary${NC}"
echo -e "${BOLD}================================${NC}"
echo ""

# Test counts (convert empty strings to 0)
PASSED_COUNT=${PASSED_COUNT:-0}
FAILED_COUNT=${FAILED_COUNT:-0}
ERROR_COUNT=${ERROR_COUNT:-0}
WARNING_COUNT=${WARNING_COUNT:-0}

echo -e "${BOLD}Tests:${NC}"
if [ "$PASSED_COUNT" -gt 0 ]; then
    echo -e "  ${GREEN}✓ Passed:${NC}   $PASSED_COUNT"
fi
if [ "$FAILED_COUNT" -gt 0 ]; then
    echo -e "  ${RED}✗ Failed:${NC}   $FAILED_COUNT"
fi
if [ "$ERROR_COUNT" -gt 0 ]; then
    echo -e "  ${RED}✗ Errors:${NC}   $ERROR_COUNT"
fi
if [ "$WARNING_COUNT" -gt 0 ]; then
    echo -e "  ${YELLOW}⚠ Warnings:${NC} $WARNING_COUNT"
fi
echo ""

# Coverage
if [ "$RUN_COVERAGE" = true ] && [ -n "$COVERAGE_PCT" ]; then
    echo -e "${BOLD}Coverage:${NC}"
    if [ "$COVERAGE_PCT" -ge "$COVERAGE_THRESHOLD" ]; then
        echo -e "  ${GREEN}✓ Service Coverage:${NC} ${COVERAGE_PCT}% (threshold: ${COVERAGE_THRESHOLD}%)"
    else
        echo -e "  ${RED}✗ Service Coverage:${NC} ${COVERAGE_PCT}% (threshold: ${COVERAGE_THRESHOLD}%)"
    fi
    echo ""
    echo -e "${BLUE}Coverage report:${NC} htmlcov/index.html"
    echo ""
fi

# Exit code determination
EXIT_CODE=0
FAILURE_REASONS=()

if [ "$TEST_EXIT_CODE" -ne 0 ]; then
    EXIT_CODE=1

    if [ "$FAILED_COUNT" -gt 0 ] || [ "$ERROR_COUNT" -gt 0 ]; then
        FAILURE_REASONS+=("Test failures detected")
    fi

    if [ "$RUN_COVERAGE" = true ] && [ -n "$COVERAGE_PCT" ]; then
        if [ "$COVERAGE_PCT" -lt "$COVERAGE_THRESHOLD" ]; then
            FAILURE_REASONS+=("Coverage below threshold (${COVERAGE_PCT}% < ${COVERAGE_THRESHOLD}%)")
        fi
    fi
fi

# Print final status
echo -e "${BOLD}================================${NC}"
if [ "$EXIT_CODE" -eq 0 ]; then
    echo -e "${GREEN}${BOLD}  ✓ ALL CHECKS PASSED${NC}"
    echo -e "${BOLD}================================${NC}"
    echo ""
    echo -e "${GREEN}✓ All tests passed${NC}"
    if [ "$RUN_COVERAGE" = true ]; then
        echo -e "${GREEN}✓ Coverage threshold met (${COVERAGE_PCT}% >= ${COVERAGE_THRESHOLD}%)${NC}"
    fi
else
    echo -e "${RED}${BOLD}  ✗ CHECKS FAILED${NC}"
    echo -e "${BOLD}================================${NC}"
    echo ""
    echo -e "${RED}Failure reasons:${NC}"
    for reason in "${FAILURE_REASONS[@]}"; do
        echo -e "  ${RED}✗${NC} $reason"
    done
    echo ""

    # Print diagnostic information
    echo -e "${YELLOW}${BOLD}Diagnostic Information:${NC}"
    echo ""

    if [ "$FAILED_COUNT" -gt 0 ] || [ "$ERROR_COUNT" -gt 0 ]; then
        echo -e "${YELLOW}Failed/Error Tests:${NC}"
        echo "$TEST_OUTPUT" | grep -A 2 "FAILED\|ERROR" || echo "  (See output above)"
        echo ""
    fi

    if [ "$RUN_COVERAGE" = true ] && [ -n "$COVERAGE_PCT" ]; then
        if [ "$COVERAGE_PCT" -lt "$COVERAGE_THRESHOLD" ]; then
            echo -e "${YELLOW}Coverage Details:${NC}"
            echo -e "  Current:   ${COVERAGE_PCT}%"
            echo -e "  Required:  ${COVERAGE_THRESHOLD}%"
            echo -e "  Gap:       $((COVERAGE_THRESHOLD - COVERAGE_PCT))%"
            echo ""
            echo -e "${YELLOW}To improve coverage:${NC}"
            echo -e "  1. Check the HTML coverage report: htmlcov/index.html"
            echo -e "  2. Focus on files with low coverage"
            echo -e "  3. Add tests for uncovered code paths"
            echo ""
        fi
    fi

    echo -e "${YELLOW}To debug failures:${NC}"
    echo -e "  1. Run specific test: $PYTEST backend/tests/test_file.py::test_name -vv"
    echo -e "  2. Run with full output: $PYTEST backend/tests/ -vv -s"
    echo -e "  3. Run single test file: $PYTEST backend/tests/test_file.py -v"
fi

echo ""
exit $EXIT_CODE
