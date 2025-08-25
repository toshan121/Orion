# Orion Algorithm Trading Strategies Reference

## Quick Reference

| Algorithm | Order Type Hint | Best Use Case | Market Impact |
|-----------|----------------|---------------|---------------|
| Marketable Limit | `MARKETABLE_LIMIT` | Default, quick fills | Low |
| Adaptive Patient | `ADAPTIVE_PATIENT` | Large orders, minimize impact | Minimal |
| Adaptive Normal | `ADAPTIVE_NORMAL` | Standard institutional | Moderate |
| Adaptive Urgent | `ADAPTIVE_URGENT` | Must-fill, risk events | Higher |
| VWAP | `VWAP` | Benchmark trades | Low-Moderate |
| TWAP | `TWAP` | Avoid timing risk | Low |
| EOD Acceleration | `EOD_ACCELERATION` | End-of-day liquidation | Increasing |

## Detailed Descriptions

### 1. MARKETABLE_LIMIT (Default)
- **Description**: Places limit order slightly through the market
- **When to use**: Most orders, especially in liquid stocks with tight spreads
- **Behavior**: Places limit at ask+$0.01 for buys, bid-$0.01 for sells
- **Pros**: Quick execution with price protection
- **Cons**: May not fill in fast-moving markets

### 2. ADAPTIVE_PATIENT
- **Description**: IB's Adaptive algorithm with Patient priority
- **When to use**: Large orders where minimizing market impact is critical
- **Behavior**: Waits for favorable prices, may take longer to fill
- **Pros**: Minimal market impact, better average price
- **Cons**: May not complete if market moves away

### 3. ADAPTIVE_NORMAL
- **Description**: IB's Adaptive algorithm with Normal priority
- **When to use**: Standard institutional orders
- **Behavior**: Balances between speed and price improvement
- **Pros**: Good fill rate with reasonable impact
- **Cons**: Middle-ground approach may not be optimal for extremes

### 4. ADAPTIVE_URGENT
- **Description**: IB's Adaptive algorithm with Urgent priority
- **When to use**: Risk events, stop losses, must-fill scenarios
- **Behavior**: Aggressively crosses spread to ensure completion
- **Pros**: High fill certainty
- **Cons**: Higher market impact and slippage

### 5. VWAP (Volume Weighted Average Price)
- **Description**: Executes to match or beat the day's VWAP
- **When to use**: Benchmark-sensitive trades, institutional orders
- **Behavior**: Distributes order throughout the day following volume patterns
- **Configuration**: 
  - Default: 9:30 AM to 4:00 PM
  - Customizable start/end times
- **Pros**: Matches institutional benchmarks
- **Cons**: Requires sufficient time to execute

### 6. TWAP (Time Weighted Average Price)
- **Description**: Evenly distributes execution over time period
- **When to use**: Avoid timing risk, steady accumulation/distribution
- **Behavior**: Splits order into equal slices over duration
- **Configuration**:
  - Default: 60 minutes
  - Customizable duration
- **Pros**: Predictable, avoids timing risk
- **Cons**: Ignores volume patterns, may trade in illiquid periods

### 7. EOD_ACCELERATION (Phased End-of-Day)
- **Description**: Accelerates execution approaching market close
- **When to use**: End-of-day liquidation, MOC alternative
- **Behavior**: 
  - T-30min to T-5min: PATIENT (minimize impact)
  - T-5min to T-1min: NORMAL (balanced)
  - T-1min to Close: URGENT (ensure completion)
- **Pros**: Intelligent acceleration, adapts to fill rate
- **Cons**: Complex, requires monitoring

## API Usage Examples

### Basic Order (Marketable Limit)
```json
POST http://localhost:8001/api/v1/route
{
    "symbol": "AAPL",
    "side": "BUY",
    "quantity": 100,
    "order_type_hint": "MARKETABLE_LIMIT"
}
```

### Patient Execution (Large Order)
```json
POST http://localhost:8001/api/v1/route
{
    "symbol": "SPY",
    "side": "BUY",
    "quantity": 10000,
    "order_type_hint": "ADAPTIVE_PATIENT",
    "market_context": {
        "bid": 420.50,
        "ask": 420.52,
        "last_price": 420.51
    }
}
```

### VWAP Benchmark Trade
```json
POST http://localhost:8001/api/v1/route
{
    "symbol": "QQQ",
    "side": "SELL",
    "quantity": 5000,
    "order_type_hint": "VWAP"
}
```

### TWAP Over 2 Hours
```json
POST http://localhost:8001/api/v1/route
{
    "symbol": "MSFT",
    "side": "BUY",
    "quantity": 2000,
    "order_type_hint": "TWAP"
}
```

### End-of-Day Liquidation
```json
POST http://localhost:8001/api/v1/route
{
    "symbol": "NVDA",
    "side": "SELL",
    "quantity": 1000,
    "order_type_hint": "EOD_ACCELERATION"
}
```

## Decision Tree

```
Is this a risk event or stop loss?
├─ YES → ADAPTIVE_URGENT or MARKETABLE_LIMIT
└─ NO → Continue
    │
    Is this end-of-day (last 30 minutes)?
    ├─ YES → EOD_ACCELERATION
    └─ NO → Continue
        │
        Is this a benchmark-sensitive trade?
        ├─ YES → VWAP (match daily VWAP)
        └─ NO → Continue
            │
            Is timing risk a concern?
            ├─ YES → TWAP (even distribution)
            └─ NO → Continue
                │
                Is this a large order (>1% ADV)?
                ├─ YES → ADAPTIVE_PATIENT
                └─ NO → Continue
                    │
                    Is market volatile or wide spread?
                    ├─ YES → ADAPTIVE_NORMAL
                    └─ NO → MARKETABLE_LIMIT (default)
```

## Performance Metrics

Algorithms are evaluated using TCA (Transaction Cost Analysis):
- **Slippage**: Difference between expected and actual price
- **Market Impact**: Price movement caused by the order
- **Fill Rate**: Percentage completed within time window
- **Execution Score**: Overall quality score (0-100)

Access TCA metrics:
```
GET http://localhost:8003/api/v1/summary/{symbol}?days=7
```

## Tips for Alpha Strategy

When sending orders from your alpha strategy:

1. **Include market context** for better execution:
```python
order = {
    "symbol": "AAPL",
    "side": "BUY", 
    "quantity": 100,
    "order_type_hint": "ADAPTIVE_NORMAL",
    "market_context": {
        "bid": 150.00,
        "ask": 150.02,
        "last_price": 150.01,
        "bid_size": 500,
        "ask_size": 300
    }
}
```

2. **Use appropriate algo for signal confidence**:
   - High confidence, urgent: `ADAPTIVE_URGENT`
   - High confidence, patient: `VWAP` or `ADAPTIVE_PATIENT`
   - Medium confidence: `ADAPTIVE_NORMAL`
   - Low confidence: `TWAP` to average in

3. **Consider market conditions**:
   - Tight spread (<5 bps): `MARKETABLE_LIMIT`
   - Normal spread (5-20 bps): `ADAPTIVE_NORMAL`
   - Wide spread (>20 bps): `ADAPTIVE_PATIENT`

4. **Monitor fill progress**:
```python
# Check order status
GET http://localhost:8001/api/v1/order/{order_id}/status
```

## Testing Algos

Test with small quantities first:
```bash
# Test Patient Adaptive with 1 share
curl -X POST http://localhost:8001/api/v1/route \
  -H "Content-Type: application/json" \
  -d '{
    "symbol": "SPY",
    "side": "BUY",
    "quantity": 1,
    "order_type_hint": "ADAPTIVE_PATIENT"
  }'
```

Monitor in TWS to see algo behavior in real-time.