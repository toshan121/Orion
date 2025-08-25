# SIMPLE DJANGO TRADING ARCHITECTURE

## Core Principle
**ONE SERVER, REAL TRADING, NO OVER-ENGINEERING**

## What We Actually Need

1. **Oracle sends order**: `curl -X POST /api/order -d '{"symbol":"AAPL", "side":"BUY", "qty":100, "max_price":150.50}'`
2. **Server executes**: Places order, chases up to max_price
3. **TCA validates**: Checks execution quality with LLM
4. **Alert on issues**: Notifies if something goes wrong

## Architecture

```
┌─────────────┐     HTTP POST      ┌──────────────┐
│   Oracle    │ ──────────────────> │              │
│  (curls)    │                     │              │     ┌─────────┐
└─────────────┘                     │    Django    │ <───>│  Redis  │
                                    │    Server    │      │ (market │
┌─────────────┐     WebSocket      │              │      │  data)  │
│   Alpaca    │ <──────────────────>│              │      └─────────┘
│     API     │                     │              │
└─────────────┘                     │              │     ┌─────────┐
                                    │              │ <───>│ MongoDB │
                                    └──────────────┘      │ (trades)│
                                                          └─────────┘
```

## Endpoints

### 1. Place Order
```bash
POST /api/order
{
    "symbol": "AAPL",
    "side": "BUY",
    "quantity": 100,
    "max_price": 150.50,  # Don't chase above this
    "urgency": "urgent",  # urgent/normal/patient
    "time_limit": 120     # seconds to work order
}

Response:
{
    "order_id": "ord-001",
    "status": "working",
    "placed_at": "2025-08-15T19:45:00Z"
}
```

### 2. Order Status
```bash
GET /api/order/{order_id}

Response:
{
    "order_id": "ord-001",
    "status": "partial",
    "filled": 50,
    "remaining": 50,
    "avg_price": 150.25,
    "current_price": 150.30,
    "adjustments": [
        {"time": "19:45:05", "action": "placed", "price": 150.20},
        {"time": "19:45:35", "action": "adjusted", "price": 150.25},
        {"time": "19:46:05", "action": "partial_fill", "qty": 50}
    ]
}
```

### 3. TCA (Transaction Cost Analysis)
```bash
GET /api/tca/{order_id}

Response:
{
    "order_id": "ord-001",
    "execution_quality": "good",
    "slippage_bps": 5.2,
    "market_impact": 2.1,
    "llm_validation": {
        "verdict": "PASS",
        "reasoning": "Executed within 5bps of arrival price during volatile period",
        "context": {
            "arrival_price": 150.20,
            "vwap_period": 150.22,
            "spread_at_execution": 0.05,
            "volume_participation": "2.3%"
        }
    }
}
```

### 4. Kill Switch
```bash
POST /api/kill
{
    "action": "cancel_all",
    "reason": "emergency stop"
}
```

### 5. System Status
```bash
GET /api/status

Response:
{
    "active_orders": 3,
    "positions": {
        "AAPL": 100,
        "TSLA": 50
    },
    "buying_power": 45000.00,
    "daily_pnl": 250.00,
    "redis_connected": true,
    "alpaca_connected": true
}
```

## Core Logic (Simple!)

```python
class OrderManager:
    """The ONLY class we need"""
    
    async def execute_order(self, request):
        """
        1. Validate request
        2. Get current market price from Redis
        3. Determine initial price based on urgency
        4. Place order with Alpaca
        5. Monitor and adjust until filled or timeout
        6. Store execution in MongoDB
        7. Return result
        """
        
        # URGENT: Start at ASK (for buy)
        # NORMAL: Start at midpoint
        # PATIENT: Start at BID
        
        # Chase logic:
        # - Every 30s, check if filled
        # - If not, adjust closer to market
        # - NEVER exceed max_price
        # - Cancel if timeout
```

## Testing Strategy

### 1. Unit Tests (pytest)
```python
def test_urgent_buy_hits_ask():
    """URGENT buy should immediately hit ASK"""
    
def test_never_exceed_max_price():
    """Order should cancel if market > max_price"""
    
def test_partial_fill_handling():
    """Should handle partial fills correctly"""
```

### 2. Integration Tests (curl)
```bash
# Test buying
curl -X POST localhost:8000/api/order \
  -H "Content-Type: application/json" \
  -d '{"symbol":"AAPL","side":"BUY","quantity":10,"max_price":150.50}'

# Check status
curl localhost:8000/api/order/ord-001

# Get TCA
curl localhost:8000/api/tca/ord-001
```

### 3. End-to-End Tests
```bash
# Simulate 2min before close scenario
./test_market_close.sh
```

## Implementation Order

1. **Django Setup** (30 min)
   - Basic Django project
   - Redis connection
   - Alpaca connection
   - MongoDB connection

2. **Core Order Logic** (2 hours)
   - OrderManager class
   - Price determination
   - Chase logic
   - Max price enforcement

3. **API Endpoints** (1 hour)
   - /api/order (POST)
   - /api/order/{id} (GET)
   - /api/tca/{id} (GET)
   - /api/status (GET)

4. **Testing** (2 hours)
   - pytest unit tests
   - curl integration tests
   - Live paper trading test

5. **LLM Validation** (1 hour)
   - Pull context from Redis
   - Send to LLM for validation
   - Store verdict

## Key Principles

1. **FAIL FAST**: No silent errors
2. **REAL CODE**: No mocks, test with real Alpaca paper
3. **SIMPLE**: One Django server, not 10 microservices
4. **TRANSPARENT**: Every action logged and visible
5. **TESTABLE**: Every function has a test

## Redis Data We Need

```python
# Current quotes
alpaca_quotes_AAPL  # bid, ask, spread

# Minute bars (for LLM context)
bars_1min_AAPL_20250815  # OHLCV for the day

# Order state
order_state_ord001  # current status, adjustments
```

## No More Of This:
- ❌ 10 separate services
- ❌ Complex Kafka messaging
- ❌ Over-abstracted interfaces
- ❌ Unnecessary complexity

## Just This:
- ✅ One Django server
- ✅ Direct Alpaca API calls
- ✅ Simple Redis for market data
- ✅ MongoDB for trade history
- ✅ Clear, testable code