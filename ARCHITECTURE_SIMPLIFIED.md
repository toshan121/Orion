# ORION SIMPLIFIED ARCHITECTURE
## Fast Intraday Trading System

### ✅ NO MAJOR REFACTORING NEEDED
The system is already well-designed. We just simplified the Oracle output.

## Signal Flow (Institutional Grade)

### 1. Oracle → Minimal Signal
```python
{
    "signal_id": "oracle_123",
    "timestamp_utc": "2025-08-11T18:00:00Z",
    "symbol": "AAPL",
    "side": "BUY",
    "signal_strength": 0.85,  # Confidence 0-1
    "urgency": "high"          # high/medium/low
}
```
**That's ALL Oracle sends!** No position size, no order type, no algorithm choice.

### 2. OMS → Position Sizing
```python
# OMS calculates position using Kelly Criterion
position_size = calculate_position(
    signal_strength=0.85,  # From Oracle
    urgency="high",        # Multiplier for speed
    risk_budget=remaining_daily_risk(),
    max_position=config.max_order_size
)
# Result: 75 shares (OMS decided, not Oracle)
```

### 3. Risk Manager → Safety Check
```python
# Risk Manager validates
checks = [
    check_daily_loss_limit(),
    check_position_concentration(),
    check_kill_switch(),
    check_buying_power()
]
# APPROVED or REJECTED
```

### 4. SOR → Execution Strategy
```python
# SOR decides HOW to execute based on market
if is_premarket():
    strategy = "PEGGED_MIDPOINT"
    params = {"outside_rth": True}
elif signal.urgency == "high":
    strategy = "ADAPTIVE_URGENT"
else:
    strategy = "SMART_ROUTE"
```

### 5. Broker Gateway → Execution
Sends to IB with appropriate algorithm

## Benefits of This Design

1. **Oracle is replaceable** - Any system sending minimal signals works
2. **Fast execution** - No complex alpha combination for intraday
3. **Clean separation** - Each component does ONE thing
4. **Already built** - No major refactoring needed!

## What Changed?

### Before (Over-engineered):
- Oracle sent: symbol, side, quantity, order_type, algo_params, etc.
- Too much coupling

### After (Institutional):
- Oracle sends: symbol, side, strength, urgency
- OMS/SOR handle the rest

## For Premarket/Afterhours

The system automatically handles extended hours:
1. Oracle sends signal (doesn't care about time)
2. SOR checks market session
3. If premarket → Uses PEGGED with `outside_rth=true`
4. If regular → Uses appropriate algo

## Testing Commands

```bash
# Test minimal Oracle
python3 oracle/example_real_oracle.py

# Monitor order flow
tail -f logs/oms_redis.log
tail -f logs/risk_redis.log
tail -f logs/sor_redis.log
tail -f logs/broker_redis.log

# Check MongoDB for results
mongo
> use orion
> db.trades.find().sort({timestamp: -1}).limit(5)
```

## Position Sizing Formula (Kelly-inspired)

```python
kelly_fraction = (p - q) / b
where:
  p = signal_strength (probability of win)
  q = 1 - p (probability of loss)  
  b = 1 (assumed 1:1 win/loss for intraday)

position = base_size * (1 + kelly_fraction * 2) * urgency_multiplier
```

## Next Steps

1. Test all algorithms with simplified signals
2. Validate MongoDB records
3. Run continuous testing throughout the day
4. Build your real Oracle using `example_real_oracle.py` as template