#!/bin/bash

# Comprehensive endpoint testing script for Orion Trading System
# Tests all API endpoints with curl

echo "================================================"
echo "ORION TRADING SYSTEM - COMPREHENSIVE API TEST"
echo "================================================"
echo ""

# Color codes for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Base URLs
TRADING_URL="http://localhost:8000"
CONFIDENCE_URL="http://localhost:8001"

# Test counter
PASS=0
FAIL=0

# Function to test endpoint
test_endpoint() {
    local method=$1
    local url=$2
    local data=$3
    local description=$4
    
    echo -n "Testing: $description... "
    
    if [ "$method" == "GET" ]; then
        response=$(curl -s -o /dev/null -w "%{http_code}" "$url")
    elif [ "$method" == "POST" ]; then
        if [ -z "$data" ]; then
            response=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$url")
        else
            response=$(curl -s -o /dev/null -w "%{http_code}" -X POST -H "Content-Type: application/json" -d "$data" "$url")
        fi
    elif [ "$method" == "OPTIONS" ]; then
        response=$(curl -s -o /dev/null -w "%{http_code}" -X OPTIONS "$url")
    fi
    
    if [ "$response" == "200" ] || [ "$response" == "204" ]; then
        echo -e "${GREEN}✓ PASS${NC} (HTTP $response)"
        ((PASS++))
    else
        echo -e "${RED}✗ FAIL${NC} (HTTP $response)"
        ((FAIL++))
    fi
}

# Function to test and display response
test_with_output() {
    local method=$1
    local url=$2
    local data=$3
    local description=$4
    
    echo ""
    echo "-------------------------------------------"
    echo "$description"
    echo "-------------------------------------------"
    
    if [ "$method" == "GET" ]; then
        curl -s "$url" | python3 -m json.tool | head -20
    elif [ "$method" == "POST" ]; then
        if [ -z "$data" ]; then
            curl -s -X POST "$url" | python3 -m json.tool | head -20
        else
            curl -s -X POST -H "Content-Type: application/json" -d "$data" "$url" | python3 -m json.tool | head -20
        fi
    fi
    echo "..."
}

echo "================================"
echo "1. TRADING SERVER ENDPOINTS"
echo "================================"
echo ""

# System Status
test_endpoint "GET" "$TRADING_URL/api/status" "" "System Status"
test_endpoint "GET" "$TRADING_URL/api/risk/status" "" "Risk Status"
test_endpoint "GET" "$TRADING_URL/api/alerts" "" "Recent Alerts"
test_endpoint "GET" "$TRADING_URL/api/tca/recent" "" "Recent TCA Analysis"
test_endpoint "GET" "$TRADING_URL/api/daily-summary" "" "Daily Summary"

# Order Management
test_endpoint "POST" "$TRADING_URL/api/order" '{
    "symbol": "ETHUSD",
    "side": "BUY",
    "quantity": 0.001,
    "max_price": 5000,
    "urgency": "patient",
    "time_limit": 60
}' "Place Order"

test_endpoint "POST" "$TRADING_URL/api/signal" '{
    "symbol": "BTCUSD",
    "side": "BUY",
    "signal_strength": 0.5,
    "urgency": "normal",
    "strategy_id": "test",
    "reason": "Testing"
}' "Send Signal"

# Order Status (need valid order ID - using test ID)
test_endpoint "GET" "$TRADING_URL/api/order/test-order-123" "" "Order Status"
test_endpoint "GET" "$TRADING_URL/api/aggregate/test-order-123" "" "Aggregate Data"

# Kill Switch
test_endpoint "POST" "$TRADING_URL/api/kill-switch" "" "Kill Switch (Trading Server)"

echo ""
echo "================================"
echo "2. CONFIDENCE SERVER ENDPOINTS"
echo "================================"
echo ""

# Confidence Monitoring
test_endpoint "GET" "$CONFIDENCE_URL/api/ui/dashboard" "" "Confidence Dashboard"
test_endpoint "GET" "$CONFIDENCE_URL/api/ui/confidence-history?hours=24" "" "Confidence History (24h)"
test_endpoint "GET" "$CONFIDENCE_URL/api/ui/health" "" "Health Check"

# Kill Switch
test_endpoint "OPTIONS" "$CONFIDENCE_URL/api/ui/kill-switch" "" "Kill Switch Options"

echo ""
echo "================================"
echo "3. DETAILED RESPONSE EXAMPLES"
echo "================================"

# Show sample responses
test_with_output "GET" "$CONFIDENCE_URL/api/ui/dashboard" "" "CONFIDENCE DASHBOARD RESPONSE"
test_with_output "GET" "$TRADING_URL/api/status" "" "SYSTEM STATUS RESPONSE"
test_with_output "GET" "$TRADING_URL/api/risk/status" "" "RISK STATUS RESPONSE"
test_with_output "GET" "$TRADING_URL/api/daily-summary" "" "DAILY SUMMARY RESPONSE"

echo ""
echo "================================"
echo "4. VALIDATION TESTS"
echo "================================"
echo ""

# Test that confidence dashboard has no P&L
echo "Checking dashboard for anxiety-inducing fields..."
response=$(curl -s "$CONFIDENCE_URL/api/ui/dashboard")
if echo "$response" | grep -q '"pnl"\|"profit"\|"loss"\|"balance"\|"equity"'; then
    echo -e "${RED}✗ FAIL${NC} - Found P&L fields in confidence dashboard!"
    ((FAIL++))
else
    echo -e "${GREEN}✓ PASS${NC} - No P&L fields in confidence dashboard"
    ((PASS++))
fi

# Test that confidence zone is valid
echo "Checking confidence zone validity..."
zone=$(curl -s "$CONFIDENCE_URL/api/ui/dashboard" | python3 -c "import sys, json; print(json.load(sys.stdin)['confidence_zone'])" 2>/dev/null)
if [ "$zone" == "green" ] || [ "$zone" == "yellow" ] || [ "$zone" == "red" ]; then
    echo -e "${GREEN}✓ PASS${NC} - Valid confidence zone: $zone"
    ((PASS++))
else
    echo -e "${RED}✗ FAIL${NC} - Invalid confidence zone: $zone"
    ((FAIL++))
fi

# Test that health score is in range
echo "Checking health score range..."
health=$(curl -s "$CONFIDENCE_URL/api/ui/dashboard" | python3 -c "import sys, json; print(json.load(sys.stdin)['health_score'])" 2>/dev/null)
if [ "$health" -ge 0 ] && [ "$health" -le 100 ] 2>/dev/null; then
    echo -e "${GREEN}✓ PASS${NC} - Valid health score: $health"
    ((PASS++))
else
    echo -e "${RED}✗ FAIL${NC} - Invalid health score: $health"
    ((FAIL++))
fi

# Test update interval
echo "Checking update interval..."
interval=$(curl -s "$CONFIDENCE_URL/api/ui/dashboard" | python3 -c "import sys, json; print(json.load(sys.stdin)['update_interval_seconds'])" 2>/dev/null)
if [ "$interval" -ge 60 ] 2>/dev/null; then
    echo -e "${GREEN}✓ PASS${NC} - Update interval is $interval seconds (≥60)"
    ((PASS++))
else
    echo -e "${RED}✗ FAIL${NC} - Update interval too fast: $interval seconds"
    ((FAIL++))
fi

echo ""
echo "================================"
echo "5. ERROR HANDLING TESTS"
echo "================================"
echo ""

# Test invalid order
echo -n "Testing invalid order (negative quantity)... "
response=$(curl -s -o /dev/null -w "%{http_code}" -X POST -H "Content-Type: application/json" \
    -d '{"symbol": "ETHUSD", "side": "BUY", "quantity": -1, "max_price": 5000, "urgency": "normal", "time_limit": 60}' \
    "$TRADING_URL/api/order")
if [ "$response" == "200" ]; then
    # Check if it was rejected
    rejection=$(curl -s -X POST -H "Content-Type: application/json" \
        -d '{"symbol": "ETHUSD", "side": "BUY", "quantity": -1, "max_price": 5000, "urgency": "normal", "time_limit": 60}' \
        "$TRADING_URL/api/order" | python3 -c "import sys, json; print(json.load(sys.stdin).get('status', ''))" 2>/dev/null)
    if [ "$rejection" == "REJECTED" ]; then
        echo -e "${GREEN}✓ PASS${NC} - Order correctly rejected"
        ((PASS++))
    else
        echo -e "${YELLOW}⚠ WARN${NC} - Order accepted but should be rejected"
    fi
else
    echo -e "${GREEN}✓ PASS${NC} - Server rejected invalid order"
    ((PASS++))
fi

# Test very large order
echo -n "Testing very large order (should be rejected)... "
response=$(curl -s -X POST -H "Content-Type: application/json" \
    -d '{"symbol": "BTCUSD", "side": "BUY", "quantity": 999999, "max_price": 200000, "urgency": "urgent", "time_limit": 60}' \
    "$TRADING_URL/api/order" | python3 -c "import sys, json; print(json.load(sys.stdin).get('status', ''))" 2>/dev/null)
if [ "$response" == "REJECTED" ]; then
    echo -e "${GREEN}✓ PASS${NC} - Large order correctly rejected"
    ((PASS++))
else
    echo -e "${RED}✗ FAIL${NC} - Large order not rejected: $response"
    ((FAIL++))
fi

echo ""
echo "================================"
echo "6. EDUCATIONAL MESSAGES TEST"
echo "================================"
echo ""

echo "Checking educational messages..."
messages=$(curl -s "$CONFIDENCE_URL/api/ui/dashboard" | python3 -c "
import sys, json
data = json.load(sys.stdin)
messages = data.get('educational_messages', [])
for msg in messages:
    print(f'  • {msg}')
" 2>/dev/null)

if [ -n "$messages" ]; then
    echo -e "${GREEN}✓ Educational messages found:${NC}"
    echo "$messages"
    ((PASS++))
else
    echo -e "${YELLOW}⚠ No educational messages${NC}"
fi

echo ""
echo "================================"
echo "7. COMPONENT HEALTH CHECK"
echo "================================"
echo ""

echo "Checking component health..."
curl -s "$CONFIDENCE_URL/api/ui/dashboard" | python3 -c "
import sys, json
data = json.load(sys.stdin)
components = data.get('components_health', {})
for comp, status in components.items():
    status_str = '✓ Active' if status else '✗ Error'
    color = '\033[0;32m' if status else '\033[0;31m'
    print(f'{color}  {comp}: {status_str}\033[0m')
" 2>/dev/null

echo ""
echo "================================"
echo "TEST SUMMARY"
echo "================================"
echo ""
echo -e "${GREEN}Passed: $PASS${NC}"
echo -e "${RED}Failed: $FAIL${NC}"
echo ""

if [ $FAIL -eq 0 ]; then
    echo -e "${GREEN}✓ ALL TESTS PASSED!${NC}"
else
    echo -e "${YELLOW}⚠ Some tests failed. Please review.${NC}"
fi

echo ""
echo "================================"
echo "CURL EXAMPLES FOR MANUAL TESTING"
echo "================================"
echo ""
echo "# Get confidence dashboard:"
echo "curl -s $CONFIDENCE_URL/api/ui/dashboard | python3 -m json.tool"
echo ""
echo "# Get system status:"
echo "curl -s $TRADING_URL/api/status | python3 -m json.tool"
echo ""
echo "# Place an order:"
echo 'curl -X POST -H "Content-Type: application/json" \
  -d '"'"'{"symbol":"ETHUSD","side":"BUY","quantity":0.001,"max_price":5000,"urgency":"patient","time_limit":60}'"'"' \
  '"$TRADING_URL"'/api/order'
echo ""
echo "# Send a signal:"
echo 'curl -X POST -H "Content-Type: application/json" \
  -d '"'"'{"symbol":"BTCUSD","side":"BUY","signal_strength":0.5,"urgency":"normal","strategy_id":"test","reason":"Testing"}'"'"' \
  '"$TRADING_URL"'/api/signal'
echo ""
echo "# Execute kill switch (BE CAREFUL!):"
echo "curl -X POST $CONFIDENCE_URL/api/ui/kill-switch"
echo ""
echo "# Get confidence history:"
echo "curl -s $CONFIDENCE_URL/api/ui/confidence-history?hours=24 | python3 -m json.tool"
echo ""
echo "# Get risk status:"
echo "curl -s $TRADING_URL/api/risk/status | python3 -m json.tool"
echo ""
echo "# Get recent alerts:"
echo "curl -s $TRADING_URL/api/alerts | python3 -m json.tool"
echo ""
echo "# Get daily summary:"
echo "curl -s $TRADING_URL/api/daily-summary | python3 -m json.tool"