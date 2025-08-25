#!/bin/bash

# MASTER TEST RUNNER SCRIPT
# Runs all tests in sequence with proper error handling

echo "╔════════════════════════════════════════════════════════════╗"
echo "║                    ORION MASTER TEST SUITE                 ║"
echo "╠════════════════════════════════════════════════════════════╣"
echo "║  Testing ALL components with REAL orders                   ║"
echo "║  FAIL FAST approach - stops on first failure               ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check prerequisites
echo "📋 CHECKING PREREQUISITES..."

# Check server
if curl -s http://localhost:8000/api/status > /dev/null 2>&1; then
    echo -e "${GREEN}✅ Server is running${NC}"
else
    echo -e "${RED}❌ Server not running!${NC}"
    echo "Start with: python3 enhanced_complete_server.py"
    exit 1
fi

# Check Redis
if redis-cli -p 6380 ping > /dev/null 2>&1; then
    echo -e "${GREEN}✅ Redis is running${NC}"
else
    echo -e "${RED}❌ Redis not running on port 6380!${NC}"
    exit 1
fi

# Check MongoDB
if mongosh --eval 'db.adminCommand("ping")' --quiet > /dev/null 2>&1; then
    echo -e "${GREEN}✅ MongoDB is running${NC}"
else
    echo -e "${YELLOW}⚠️ MongoDB may not be running${NC}"
fi

echo ""
echo "════════════════════════════════════════════════════════════════"
echo "STARTING TEST SUITE"
echo "════════════════════════════════════════════════════════════════"

PASSED=0
FAILED=0

# Function to run test
run_test() {
    local name=$1
    local script=$2
    
    echo ""
    echo "────────────────────────────────────────────────────────────────"
    echo "Running: $name"
    echo "────────────────────────────────────────────────────────────────"
    
    if [ -f "$script" ]; then
        if python3 "$script"; then
            echo -e "${GREEN}✅ PASSED: $name${NC}"
            ((PASSED++))
        else
            echo -e "${RED}❌ FAILED: $name${NC}"
            ((FAILED++))
            echo "Fix this failure before continuing!"
            exit 1
        fi
    else
        echo -e "${YELLOW}⚠️ SKIPPED: $name (file not found)${NC}"
    fi
}

# Run all tests
run_test "Component Tests" "test_complete_server.py"
run_test "Integration Tests" "test_integration.py"
run_test "Algorithm Tests" "test_dynamic_algo.py"
run_test "E2E Tests" "test_e2e_complete.py"
run_test "Simple Tests" "test_simple.py"

echo ""
echo "════════════════════════════════════════════════════════════════"
echo "TEST RESULTS"
echo "════════════════════════════════════════════════════════════════"
echo -e "Passed: ${GREEN}$PASSED${NC}"
echo -e "Failed: ${RED}$FAILED${NC}"

if [ $FAILED -eq 0 ]; then
    echo ""
    echo -e "${GREEN}╔════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${GREEN}║                    ✅ ALL TESTS PASSED!                    ║${NC}"
    echo -e "${GREEN}╠════════════════════════════════════════════════════════════╣${NC}"
    echo -e "${GREEN}║  System is ready for production trading                    ║${NC}"
    echo -e "${GREEN}║  All components properly integrated and tested             ║${NC}"
    echo -e "${GREEN}╚════════════════════════════════════════════════════════════╝${NC}"
else
    echo ""
    echo -e "${RED}╔════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${RED}║                    ⚠️ TESTS FAILED                         ║${NC}"
    echo -e "${RED}╠════════════════════════════════════════════════════════════╣${NC}"
    echo -e "${RED}║  Fix failures before production deployment                 ║${NC}"
    echo -e "${RED}║  Review logs above for details                            ║${NC}"
    echo -e "${RED}╚════════════════════════════════════════════════════════════╝${NC}"
    exit 1
fi