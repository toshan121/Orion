# Orion Trading System - Examples

This folder contains examples and documentation for using the Orion trading system with the 10-minute oracle advantage.

## Overview

The system leverages a 10-minute delay in TWS paper trading to test algorithms with perfect foresight. We see real-time prices via Alpaca while TWS sees 10-minute delayed prices.

## Workflow

### 1. Start Services
```bash
# Start all Orion services
./start_services.sh

# Services started:
# - OMS (Order Management Service) - Port 8000
# - Risk Manager - Port 8005  
# - SOR (Smart Order Router)
# - Broker Gateway (IBKR)
# - Position Manager
# - Lifecycle Tracker - Port 8007
# - Monitoring services
```

### 2. Test Algorithm with HTTP

#### Using Python Script
```bash
# Test MARKETABLE_LIMIT strategy
python test_algo_http.py SPY BUY MARKETABLE_LIMIT

# Test ADAPTIVE strategy
python test_algo_http.py AAPL BUY ADAPTIVE

# Test VWAP strategy
python test_algo_http.py QQQ BUY VWAP
```

#### Using Bash Script
```bash
# Test with default (SPY, BUY, MARKETABLE_LIMIT)
./http_test_algo.sh

# Test specific algorithm
./http_test_algo.sh MSFT SELL PEGGED_TO_MIDPOINT
```

#### Using curl directly
```bash
# Generate trace ID
TRACE_ID=$(uuidgen | tr '[:upper:]' '[:lower:]')

# Send order to OMS
curl -X POST http://localhost:8000/api/v1/signal \
  -H "Content-Type: application/json" \
  -d '{
    "trace_id": "'$TRACE_ID'",
    "strategy_id": "TEST_ALGO",
    "symbol": "SPY",
    "side": "BUY",
    "signal_strength": 0.8,
    "order_type_hint": "MARKETABLE_LIMIT"
  }'

# Check lifecycle status
curl http://localhost:8007/api/v1/status/$TRACE_ID

# Get complete lifecycle when done
curl http://localhost:8007/api/v1/lifecycle/$TRACE_ID
```

## Pseudo Code Flow

```pseudo
// 1. System Startup
START all_services:
    - MongoDB (database)
    - Redis (pub/sub messaging)
    - OMS (receives signals, creates orders)
    - Risk Manager (validates orders)
    - SOR (decides execution strategy)
    - Broker Gateway (sends to IBKR)
    - Lifecycle Tracker (monitors completion)

// 2. Send Test Order
SEND http_request TO OMS:
    {
        trace_id: unique_id,
        symbol: "SPY",
        side: "BUY",
        strategy: "MARKETABLE_LIMIT"
    }

// 3. Order Flow Through System
OMS:
    - Create order with trace_id
    - Publish to Redis channel "order_intents"
    
RISK_MANAGER:
    - Subscribe to "order_intents"
    - Check position limits, loss limits
    - IF approved: publish to "risk_checked_orders"
    
SOR:
    - Subscribe to "risk_checked_orders"
    - Fetch real-time price from Alpaca
    - Calculate TWS delayed price (10 min ago)
    - Select execution strategy based on order_type_hint
    - Create IBKR algo order with proper price caps
    - Publish to "execution_orders"
    
BROKER_GATEWAY:
    - Subscribe to "execution_orders"
    - Place order with IBKR TWS
    - Monitor fills
    - Publish fills to "broker_events"

// 4. Lifecycle Tracking
LIFECYCLE_TRACKER:
    - Monitor all MongoDB collections for trace_id
    - Aggregate documents when order completes
    - Return complete lifecycle data

// 5. Analysis
ANALYZE results:
    - Check fill rate (should be high for MARKETABLE_LIMIT)
    - Verify execution time matches strategy
    - Confirm risk checks passed
    - Validate oracle predictions
```

## Example Output

### Successful MARKETABLE_LIMIT Order

```
============================================================
ALGORITHM TEST WITH LIFECYCLE TRACKING
============================================================

📊 Test Parameters:
   Symbol: SPY
   Side: BUY
   Strategy: MARKETABLE_LIMIT
   Trace ID: 4f7e9c81-a23b-4d89-b456-1234567890ab

📤 Sending order to OMS...
✅ Order created: ord-4f7e9c81

⏳ Monitoring execution...
   Status: ACTIVE
   Status: FILLED

📊 Getting complete lifecycle data...

============================================================
📈 LIFECYCLE ANALYSIS
============================================================

📊 Overall Results:
   Final Status: FILLED
   Total Documents: 8

💰 Fill Information:
   Fill Price: $523.45
   Filled Quantity: 15
   Total Quantity: 15
   Fill Rate: 100.0%

⏱️ Timing Analysis:
   Execution Time: 3.2 seconds

✅ Strategy Validation (MARKETABLE_LIMIT):
   ✅ MARKETABLE_LIMIT filled as expected

🛡️ Risk Checks:
   ✅ Risk check passed

🔮 Oracle Predictions:
   ✅ Prediction correct (predicted: True, actual: True)

📁 Documents by Collection:
   - orders: 1
   - risk_checks: 1
   - execution_plans: 1
   - broker_events: 2
   - fills: 1
   - oracle_predictions: 1
   - trade_lifecycles: 1

============================================================
Analysis complete
```

### Failed Order (Risk Rejection)

```
📊 Overall Results:
   Final Status: REJECTED

❌ Errors Found:
   - Rejected: Exceeds maximum position size

🛡️ Risk Checks:
   ❌ Risk check failed: Exceeds maximum position size
```

## Strategy-Specific Behavior

### MARKETABLE_LIMIT
- **Expected**: Fast execution (< 10 seconds)
- **Fill Rate**: 85-100%
- **Price**: At or better than market

### ADAPTIVE
- **Expected**: Intelligent execution over time
- **Fill Rate**: 70-90%
- **Price**: Often with price improvement

### VWAP/TWAP
- **Expected**: Slower execution (30+ seconds)
- **Fill Rate**: 60-80%
- **Price**: Close to VWAP/TWAP benchmark

### PEGGED Strategies
- **Expected**: Tracks reference price
- **Fill Rate**: Variable based on market
- **Price**: Relative to bid/ask/mid

## Troubleshooting

### Services Not Running
```bash
# Check service status
ps aux | grep python | grep -E "service|manager"

# View logs
tail -f logs/*.log

# Restart services
./start_services.sh
```

### MongoDB Connection Issues
```bash
# Check MongoDB is running
pgrep mongod

# Check authentication (creds in .env)
mongo mongodb://localhost:27017/orion --authenticationDatabase admin
```

### No Fills
```bash
# Check TWS connection
curl http://localhost:8005/health

# Check market hours
# Paper trading only works during market hours

# Verify algorithms are enabled in TWS
# File -> Global Configuration -> API -> Settings
```

## Testing Checklist

1. ✅ Start all services
2. ✅ Verify health endpoints respond
3. ✅ Send test order with trace_id
4. ✅ Monitor execution status
5. ✅ Get complete lifecycle data
6. ✅ Analyze results:
   - Fill rate matches expectations
   - Timing appropriate for strategy
   - Risk checks passed
   - Oracle predictions accurate
7. ✅ Check logs for any errors