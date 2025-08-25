#!/bin/bash

# Orion Trading System - Complete Test Suite Runner
# Run all tests with coverage report

echo "==========================================="
echo "    ORION TRADING SYSTEM TEST SUITE"
echo "==========================================="
echo ""

# Check if servers are running
echo "Checking system components..."
curl -s http://localhost:8000/api/status > /dev/null 2>&1
if [ $? -ne 0 ]; then
    echo "⚠️  Warning: Trading server not running on port 8000"
    echo "   Start with: python3 complete_trading_server.py"
fi

curl -s http://localhost:8001/api/ui/health > /dev/null 2>&1
if [ $? -ne 0 ]; then
    echo "⚠️  Warning: Confidence server not running on port 8001"
    echo "   Start with: python3 confidence_monitoring_server.py"
fi

echo ""
echo "Test Files: $(ls tests/test_*.py 2>/dev/null | wc -l | tr -d ' ')"
echo "Total Tests: $(grep -h 'def test_' tests/test_*.py 2>/dev/null | wc -l | tr -d ' ')"
echo ""

# Run tests with coverage
echo "Running test suite with coverage..."
echo "==========================================="

python3 -m pytest tests/ \
    -v \
    --tb=short \
    --cov=. \
    --cov-report=term-missing \
    --cov-report=html \
    --cov-config=.coveragerc \
    -W ignore::DeprecationWarning \
    2>&1 | tee test_results.log

# Check test results
if [ ${PIPESTATUS[0]} -eq 0 ]; then
    echo ""
    echo "✅ All tests passed!"
    echo ""
    echo "Coverage report generated:"
    echo "  - Terminal: See above"
    echo "  - HTML: htmlcov/index.html"
    echo ""
    echo "To view HTML coverage:"
    echo "  open htmlcov/index.html"
else
    echo ""
    echo "❌ Some tests failed. Check test_results.log for details."
fi

# Summary of what's tested
echo ""
echo "==========================================="
echo "Test Coverage Areas:"
echo "==========================================="
echo "✓ Alpha Decay Monitoring (Ultimate Kill Switch)"
echo "✓ Market Data Flow (Redis Streams)"
echo "✓ Signal Processing (Oracle → OMS)"
echo "✓ Order Execution (OMS → Broker)"
echo "✓ Risk Management (Position Limits)"
echo "✓ Monitoring & Adjustments"
echo "✓ TCA & Slippage Analysis"
echo "✓ Kill Switch (Emergency Stop)"
echo "✓ API Endpoints (REST)"
echo "✓ Data Persistence (MongoDB/Redis)"
echo "✓ Confidence UI (No P&L Display)"
echo "✓ System Integration (End-to-End)"
echo ""

# Check for dead code
echo "To identify dead code for removal:"
echo "  grep 'TOTAL' test_results.log"
echo ""
echo "Files with < 50% coverage should be reviewed for removal."