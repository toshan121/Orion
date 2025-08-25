# Dynamic Adjusting Algorithm - Implementation Plan

## Core Philosophy
Single sophisticated algorithm that dynamically adjusts orders based on urgency level, replacing all other algos except MarketLimit.

## Three Urgency Modes

### 1. URGENT - Take Liquidity
- **Goal**: Fill quickly at any reasonable price
- **Behavior**: 
  - BUY: Place limit at ASK + $0.01 (like pegged to offer)
  - SELL: Place limit at BID - $0.01 (like pegged to bid)
  - Hard limit cap: Max 2% above ask (buy) or below bid (sell)
  - If not filled in 2 seconds, cancel and re-peg to new bid/ask
  - Never chase beyond hard limit
- **Use Case**: When speed matters more than price

### 2. NORMAL - Midpoint Seeker
- **Goal**: Balance between price improvement and execution speed
- **Behavior**:
  - Place at midpoint: (bid + ask) / 2
  - Monitor market movement continuously
  - If midpoint moves > $0.05, cancel and replace at new midpoint
  - If spread widens > $0.50, become more aggressive
  - After 30 seconds unfilled, move 25% closer to market
  - After 60 seconds, switch to urgent mode
- **Use Case**: Standard execution with price improvement

### 3. PATIENT - Provide Liquidity
- **Goal**: Best price, earn rebates, provide liquidity
- **Behavior**:
  - BUY: Place at BID (join the bid queue)
  - SELL: Place at ASK (join the ask queue)
  - Only adjust if market moves > 1% away
  - Never chase the market
  - Wait indefinitely to be taken
  - Cancel only if risk limits triggered
- **Use Case**: When time is available and best price matters

## Technical Architecture

### 1. Market Data Subscription
```python
class MarketDataManager:
    - Subscribe to real-time bid/ask/last via ezib-async
    - Maintain rolling window of prices (last 100 ticks)
    - Calculate metrics: spread, volatility, momentum
    - Publish updates to algo engine at 100ms intervals
```

### 2. Order Execution Engine
```python
class DynamicOrderExecutor:
    - Place initial order based on strategy
    - Track order ID and status
    - Handle partial fills
    - Manage order lifecycle
```

### 3. Dynamic Adjustment Logic
```python
class AdjustmentEngine:
    - Monitor market vs order price
    - Decision logic for cancel/replace
    - Track adjustment history
    - Implement backoff strategies
```

### 4. Fill Tracking
```python
class FillTracker:
    - Accumulate partial fills
    - Calculate remaining quantity
    - Track average fill price
    - Report execution quality metrics
```

## Key Parameters

### Urgent Mode
- Initial offset: $0.01 from bid/ask
- Hard limit: 2% from initial bid/ask
- Adjustment frequency: Every 2 seconds
- Max adjustments: 10 before failing

### Normal Mode
- Initial placement: Midpoint
- Adjustment threshold: $0.05 movement
- Time escalation: 30s, 60s, 90s
- Spread threshold: $0.50 for aggression

### Patient Mode
- Initial placement: At bid/ask
- Adjustment threshold: 1% price movement
- Max wait time: Unlimited
- Queue position awareness: Yes

## Order State Machine

```
PENDING -> PLACED -> WORKING -> [FILLED | PARTIALLY_FILLED | CANCELLED]
                 ↓                           ↓
              ADJUSTING ←────────────────────┘
                 ↓
              REPLACED -> WORKING
```

## Risk Controls

1. **Position Limits**
   - Max order size per symbol
   - Max position per symbol
   - Sector concentration limits

2. **Price Limits**
   - Hard caps for urgent orders
   - Max slippage allowed
   - Circuit breaker triggers

3. **Time Limits**
   - Max time in market per order
   - Escalation timeouts
   - Market hours awareness

## Testing Strategy

### Unit Tests
1. Test each urgency mode independently
2. Mock market data scenarios
3. Verify adjustment logic triggers
4. Test partial fill handling

### Integration Tests
1. Test with real ezib-async connection
2. Verify order placement/cancellation
3. Test market data subscription
4. Validate fill callbacks

### Scenario Tests
1. **Trending Market**: Price moving in one direction
2. **Choppy Market**: Price oscillating rapidly
3. **Wide Spread**: Test behavior with illiquid symbols
4. **Partial Fills**: Test accumulation logic
5. **Market Gaps**: Test hard limit protection

### Performance Tests
1. Latency measurement (market data -> decision -> order)
2. Throughput testing (orders per second)
3. Memory/CPU usage under load
4. Network failure recovery

## Monitoring & Metrics

### Real-time Metrics
- Orders per minute
- Fill rate by strategy
- Average slippage
- Adjustment frequency
- Cancel/replace ratio

### Quality Metrics
- Price improvement vs arrival price
- Time to fill distribution
- Slippage by urgency mode
- Rebate capture (patient mode)

## Implementation Phases

### Phase 1: Core Infrastructure
- Set up ezib-async connection
- Implement market data subscription
- Basic order placement/cancellation

### Phase 2: Urgent Mode
- Implement pegged-like behavior
- Add hard limit protection
- Test with paper trading

### Phase 3: Normal Mode
- Implement midpoint logic
- Add dynamic adjustment
- Time-based escalation

### Phase 4: Patient Mode
- Implement passive posting
- Queue management
- Rebate tracking

### Phase 5: Integration
- Connect to Redis architecture
- Add monitoring/logging
- Performance optimization

### Phase 6: Testing & Validation
- Complete test suite
- Paper trading validation
- Performance benchmarking

## Success Criteria

1. **Urgent Mode**: 95% fill rate within 10 seconds
2. **Normal Mode**: Average slippage < 0.1% with 90% fill rate
3. **Patient Mode**: Price improvement > 0.05% on 50% of orders
4. **Overall**: System handles 100 orders/second with <10ms decision latency