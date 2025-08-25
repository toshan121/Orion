#!/bin/bash
# HTTP Test for Algorithm with Trace ID and Lifecycle Callback
# Tests one algo at a time and prints complete lifecycle

echo "========================================"
echo "ALGORITHM TEST WITH LIFECYCLE TRACKING"
echo "========================================"

# Configuration
OMS_URL="http://localhost:8000/api/v1/signal"
LIFECYCLE_URL="http://localhost:8007/api/v1/lifecycle"
SYMBOL="${1:-SPY}"
SIDE="${2:-BUY}"
STRATEGY="${3:-MARKETABLE_LIMIT}"

# Generate unique trace ID
TRACE_ID=$(uuidgen | tr '[:upper:]' '[:lower:]')

echo ""
echo "Test Parameters:"
echo "  Symbol: $SYMBOL"
echo "  Side: $SIDE"
echo "  Strategy: $STRATEGY"
echo "  Trace ID: $TRACE_ID"
echo ""

# Get market data first
echo "📊 Getting market data..."
MARKET_DATA=$(curl -s "http://localhost:8006/api/v1/market/$SYMBOL" 2>/dev/null || echo "{}")

# Send order to OMS
echo "📤 Sending order to OMS..."
RESPONSE=$(curl -s -X POST $OMS_URL \
  -H "Content-Type: application/json" \
  -d "{
    \"trace_id\": \"$TRACE_ID\",
    \"strategy_id\": \"HTTP_TEST\",
    \"symbol\": \"$SYMBOL\",
    \"side\": \"$SIDE\",
    \"signal_strength\": 0.8,
    \"order_type_hint\": \"$STRATEGY\"
  }")

echo "Response: $RESPONSE"

# Extract order ID
ORDER_ID=$(echo $RESPONSE | python3 -c "import sys, json; print(json.load(sys.stdin).get('order_id', ''))" 2>/dev/null)

if [ -z "$ORDER_ID" ]; then
  echo "❌ Failed to create order"
  exit 1
fi

echo "✅ Order created: $ORDER_ID"

# Wait for execution
echo ""
echo "⏳ Waiting for execution (up to 60 seconds)..."

for i in {1..30}; do
  sleep 2
  
  # Check lifecycle status
  STATUS=$(curl -s "http://localhost:8007/api/v1/status/$TRACE_ID" 2>/dev/null)
  
  if [ ! -z "$STATUS" ]; then
    STATE=$(echo $STATUS | python3 -c "import sys, json; print(json.load(sys.stdin).get('status', ''))" 2>/dev/null)
    
    if [ "$STATE" = "COMPLETED" ] || [ "$STATE" = "FAILED" ] || [ "$STATE" = "TIMEOUT" ]; then
      echo "   Status: $STATE"
      break
    fi
  fi
  
  echo -n "."
done

echo ""
echo ""
echo "========================================"
echo "📊 COMPLETE LIFECYCLE DATA"
echo "========================================"

# Get complete lifecycle
LIFECYCLE=$(curl -s "$LIFECYCLE_URL/$TRACE_ID" 2>/dev/null)

if [ -z "$LIFECYCLE" ]; then
  echo "❌ No lifecycle data found"
else
  # Pretty print the lifecycle
  echo "$LIFECYCLE" | python3 -m json.tool
  
  # Extract summary
  echo ""
  echo "========================================"
  echo "📈 SUMMARY"
  echo "========================================"
  
  echo "$LIFECYCLE" | python3 -c "
import sys, json
data = json.load(sys.stdin)
summary = data.get('summary', {})

print(f\"Total Documents: {summary.get('total_documents', 0)}\")
print(f\"Final Status: {summary.get('final_status', 'UNKNOWN')}\")
print(f\"Fill Price: \${summary.get('fill_price', 0):.2f}\" if summary.get('fill_price') else \"Fill Price: None\")
print(f\"Filled Quantity: {summary.get('filled_quantity', 0)}\")
print(f\"Total Quantity: {summary.get('total_quantity', 0)}\")

if summary.get('errors'):
    print(f\"\\n⚠️ Errors:\")
    for error in summary['errors']:
        print(f\"  - {error}\")

# Count by collection
print(f\"\\n📁 Documents by Collection:\")
for collection, count in summary.get('collections', {}).items():
    print(f\"  - {collection}: {count}\")
"
fi

echo ""
echo "========================================"
echo "Test complete"