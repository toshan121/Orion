# IB SIMULATOR & MARKET REPLAY ARCHITECTURE
**Last Updated**: 2025-08-08
**Status**: PRODUCTION READY WITH VALIDATIONS

## 🎯 CORE PHILOSOPHY
> "Fail loud, fail often, and use every single failure to make the code stronger"
> "Build a foundation of truth, not fake successes"

## 📊 MARKET REPLAY ARCHITECTURE

### Redis Market Data Sources
```yaml
LOCAL_REDIS:
  host: localhost
  port: 6379
  purpose: Orion state management, market data cache
  
MARKET_REPLAY_REDIS:
  host: 192.168.0.32
  port: 6379
  channel: market_data_stream_redis
  data: Real-time market replay (currently AAPL)
```

### Data Flow
```
Market Replay Redis (192.168.0.32:6379)
    ↓ [market_data_stream_redis channel]
Market Data Cache (local Redis)
    ↓
Simulated IB Gateway (port 4001)
    ↓
Broker Gateway (connects to 4001 in simulation mode)
    ↓
Orion Components (OMS, Risk, SOR)
```

## 🔄 SIMULATOR ARCHITECTURE

### Component Switch Point
**ONLY ONE SWITCH**: Broker Gateway
- Production: Connects to real IB TWS (port 7497)
- Simulation: Connects to simulator (port 4001)
- Switch via: `IB_SIMULATION=TRUE` in .env

### Simulated IB Gateway Features
1. **Ultra-Realistic Execution** (Almgren-Chriss model)
   - Permanent impact: η × σ × √quantity
   - Temporary impact: λ × σ × (trade_rate)^0.6
   - Market drift: Random walk component

2. **Order Types Supported**
   - MKT: Market orders with realistic slippage
   - LMT: Limit orders with queue position simulation
   - ADAPTIVE: Patient/Normal/Urgent variants
   - PEG MID: Pegged to midpoint
   - VWAP/TWAP: Time-based execution
   - ICEBERG: Hidden quantity orders

3. **Market Microstructure**
   ```python
   SPY: spread=1.5bps, avg_trade=200, volume=75M
   AAPL: spread=2.5bps, avg_trade=100, volume=50M
   TSLA: spread=5.0bps, avg_trade=50, volume=30M
   ```

## 📝 ALPHA → OMS SCHEMA CONTRACT

### Expected Schema from Alpha Engine
```json
{
  "signal_id": "string (UUID)",
  "timestamp_utc": "ISO 8601 datetime",
  "strategy_id": "string",
  "symbol": "string (ticker)",
  "side": "BUY|SELL",
  "signal_strength": "float (0.0-1.0)",
  "order_type_hint": "MARKET|LIMIT|ADAPTIVE_*|VWAP|TWAP|PEGGED|EOD_ACCELERATION",
  "market_context": {
    "bid": "float",
    "ask": "float", 
    "last_price": "float",
    "volume": "integer",
    "volatility": "float (optional)",
    "spread_bps": "float (optional)"
  },
  "risk_params": {
    "max_slippage_bps": "float (optional)",
    "max_participation_rate": "float (optional)",
    "urgency": "PATIENT|NORMAL|URGENT (optional)"
  }
}
```

## 🛡️ CRITICAL VALIDATIONS TO ADD

### 1. OMS Validations
```python
# Signal validation
assert signal.signal_strength >= 0 and signal.signal_strength <= 1.0
assert signal.side in ['BUY', 'SELL']
assert signal.symbol and len(signal.symbol) <= 10
assert signal.timestamp_utc <= datetime.utcnow()  # No future signals

# Market context validation
assert market.bid > 0 and market.ask > 0
assert market.ask > market.bid  # No inverted spreads
assert (market.ask - market.bid) / market.bid * 10000 < 100  # Spread < 100bps

# Position sizing validation
assert quantity > 0 and quantity <= MAX_ORDER_SIZE
assert quantity * price <= MAX_NOTIONAL_VALUE
```

### 2. Risk Manager Validations
```python
# Daily loss check
assert current_daily_pnl > -DAILY_LOSS_LIMIT

# Position concentration
assert position[symbol] / total_portfolio < MAX_CONCENTRATION

# Order frequency (anti-spoofing)
assert orders_last_minute < MAX_ORDERS_PER_MINUTE

# Kill switch
if redis.get('KILL_SWITCH') == 'ACTIVE':
    raise Exception("KILL SWITCH ACTIVE - NO NEW ORDERS")
```

### 3. SOR Validations
```python
# Algo selection validation
assert order_type_hint in SUPPORTED_ALGOS
if order_type_hint == 'VWAP':
    assert end_time > start_time
    assert (end_time - start_time).seconds >= 60  # Min 1 minute

# Market hours check
if not is_market_open():
    assert order.allow_outside_rth == True
```

### 4. Broker Gateway Validations
```python
# Connection validation
assert self.ib_connected == True
assert self.next_order_id is not None

# Order validation before sending
assert order.totalQuantity > 0
assert order.action in ['BUY', 'SELL']
if order.orderType == 'LMT':
    assert order.lmtPrice > 0
    
# Execution validation
assert fill_price > 0
assert filled_quantity <= order.totalQuantity
assert abs(fill_price - expected_price) / expected_price < 0.10  # Max 10% deviation
```

### 5. MongoDB Persistence Validations
```python
# Execution plan validation
assert plan['parent_order_id'] is not None
assert plan['signal_time'] <= plan['oms_time'] <= plan['risk_time']
assert plan['filled_quantity'] <= plan['total_quantity']

# Slippage validation
if plan['slippage_bps']:
    assert -1000 < plan['slippage_bps'] < 1000  # Sanity check
    
# Timestamp validation
assert plan['first_fill_time'] >= plan['sor_time']
```

## 💰 SLIPPAGE CALCULATION

### Primary Method: Real-time from Simulator
```python
slippage_bps = ((fill_price / arrival_price) - 1) * 10000  # BUY
slippage_bps = (1 - (fill_price / arrival_price)) * 10000  # SELL
```

### Backup Method: Alpaca Historical Data
```python
from alpaca.data import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest

# Get bars around execution time
client = StockHistoricalDataClient(api_key, secret_key)
request = StockBarsRequest(
    symbol_or_symbols=symbol,
    start=execution_time - timedelta(seconds=30),
    end=execution_time + timedelta(seconds=30),
    timeframe='1Sec'
)
bars = client.get_stock_bars(request)

# Calculate slippage vs NBBO at execution
arrival_mid = (bars[0].high + bars[0].low) / 2
slippage_bps = ((fill_price / arrival_mid) - 1) * 10000
```

### Fallback: Market Data Cache
```python
# Cache market data in Redis
redis_cache.setex(
    f"market:{symbol}:{timestamp}",
    ttl=3600,  # 1 hour TTL
    value=json.dumps({
        'bid': bid,
        'ask': ask,
        'last': last,
        'volume': volume
    })
)
```

## 🔴 CRITICAL FAILURE POINTS TO MONITOR

1. **NULL/None Values**
   - NEVER accept None for critical fields
   - Validate at boundaries
   - Fail loud: `raise ValueError(f"NULL {field} NOT ALLOWED")`

2. **Race Conditions**
   - Use RLock for all shared state
   - Positions, orders, market data
   - Test with concurrent orders

3. **Connection Failures**
   - Redis disconnection
   - MongoDB disconnection
   - IB/Simulator disconnection
   - Kafka producer/consumer failures

4. **Data Integrity**
   - Inverted spreads
   - Negative prices
   - Future timestamps
   - Impossible fills (price outside NBBO)

## 📊 MONGODB COLLECTIONS

### execution_plans
```javascript
{
  parent_order_id: "ord-123",
  signal_id: "sig-456",
  status: "FILLED|CANCELLED|ERROR|RISK_REJECTED",
  
  // Lifecycle
  signal_time: ISODate(),
  oms_time: ISODate(),
  risk_time: ISODate(),
  sor_time: ISODate(),
  first_fill_time: ISODate(),
  
  // Execution
  total_quantity: 1000,
  filled_quantity: 1000,
  average_fill_price: 450.05,
  
  // Slippage
  arrival_price: 450.00,
  slippage_bps: 1.11,
  execution_time_ms: 1234
}
```

### trades
```javascript
{
  parent_order_id: "ord-123",
  execution_time: ISODate(),
  symbol: "SPY",
  side: "BUY",
  quantity: 100,
  price: 450.05,
  commission: 0.65
}
```

### slippage_metrics
```javascript
{
  parent_order_id: "ord-123",
  symbol: "SPY",
  slippage_bps: 1.11,
  execution_time_ms: 1234,
  strategy_id: "ADAPTIVE_NORMAL",
  market_impact_bps: 0.8,
  timing_cost_bps: 0.31
}
```

## 🚀 RUNNING THE SYSTEM

### Development Mode (with Simulator)
```bash
# Terminal 1: Start market replay
export IB_SIMULATION=TRUE
python start_market_replay.py

# Terminal 2: Start all services
python start_all_services.py

# Terminal 3: Send test signals
python send_test_signals.py

# Terminal 4: Monitor MongoDB
mongo orion_trading --eval "db.execution_plans.find().pretty()"
```

### Production Mode (with Real IB)
```bash
# Ensure TWS is running
export IB_SIMULATION=FALSE
python start_all_services.py
```

## ⚠️ HONEST FAILURES TO EXPECT

1. **Market Data Gaps**
   - Redis stream interruptions
   - Missing symbols in cache
   - ACTION: Use Alpaca fallback

2. **Order Rejections**
   - Risk limit breaches
   - Invalid market conditions
   - ACTION: Log, alert, move on

3. **Slippage Outliers**
   - Large orders in thin markets
   - Volatility spikes
   - ACTION: Flag for review, don't hide

4. **Connection Drops**
   - Network issues
   - Service restarts
   - ACTION: Reconnect with backoff

## 📈 SUCCESS METRICS

```python
# System Health
assert successful_orders / total_orders > 0.95
assert avg_slippage_bps < 10
assert execution_time_p99 < 5000  # ms

# Data Quality
assert market_data_coverage > 0.99
assert mongodb_write_success > 0.999
assert redis_availability > 0.99

# Risk Compliance
assert daily_loss_breaches == 0
assert position_limit_breaches == 0
assert kill_switch_activations < 2
```

## 🔑 KEY TAKEAWAYS

1. **One Switch Point**: Only Broker Gateway changes between real/simulation
2. **Fail Loud**: Every validation should raise clear exceptions
3. **Real Data**: Market replay from Redis, not synthetic
4. **Complete Persistence**: Every order lifecycle in MongoDB
5. **Multiple Fallbacks**: Redis cache → Alpaca → Default values
6. **Ultra-Realistic**: Slippage based on actual market microstructure

---

**Remember**: "Your goal isn't to get it right the first time; it's to iterate quickly and build something that's truly robust."