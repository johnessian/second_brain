#!/bin/bash
#
# Quick Test Script for Local Development
#
# Fast test runner without full CI/CD checks.
# Use this during development for quick feedback.
#

PYTEST="backend/venv/bin/pytest"

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

case "${1:-all}" in
    all)
        echo -e "${BLUE}Running all tests...${NC}"
        $PYTEST backend/tests/ -v
        ;;
    unit)
        echo -e "${BLUE}Running unit tests...${NC}"
        $PYTEST backend/tests/test_baseline.py backend/tests/test_services/ -v
        ;;
    int|integration)
        echo -e "${BLUE}Running integration tests...${NC}"
        $PYTEST backend/tests/test_integration/ -v
        ;;
    cov|coverage)
        echo -e "${BLUE}Running tests with coverage...${NC}"
        $PYTEST backend/tests/ --cov=backend/services --cov-report=term-missing --cov-report=html
        echo -e "${GREEN}Coverage report: htmlcov/index.html${NC}"
        ;;
    fast|f)
        echo -e "${BLUE}Running fast tests (no coverage, quiet)...${NC}"
        $PYTEST backend/tests/ -q
        ;;
    *)
        echo "Usage: $0 [all|unit|int|cov|fast]"
        echo ""
        echo "  all   - Run all tests (default)"
        echo "  unit  - Run only unit tests"
        echo "  int   - Run only integration tests"
        echo "  cov   - Run with coverage report"
        echo "  fast  - Quick run (quiet mode)"
        exit 1
        ;;
esac
