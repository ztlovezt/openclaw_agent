#!/bin/bash
# Ralph Loop Lite - Test Runner Script
# Usage: ./scripts/run_tests.sh

set -e

echo "=================================="
echo "Running Ralph Loop Lite Tests"
echo "=================================="

# Check if pytest is installed
if ! command -v pytest &> /dev/null; then
    echo "pytest not found, installing..."
    pip install pytest pytest-cov
fi

# Run tests with coverage
echo ""
echo "Running tests with coverage..."
pytest tests/ -v \
    --cov=agents.prompt \
    --cov-report=html \
    --cov-report=term \
    --cov-branch \
    --cov-config=.coveragerc

# Check coverage threshold
echo ""
echo "=================================="
echo "Coverage Report Summary"
echo "=================================="
python -c "
import coverage
cov = coverage.Coverage()
cov.load()
cov.report()
"

echo ""
echo "HTML report generated: htmlcov/index.html"
echo "All tests completed!"
