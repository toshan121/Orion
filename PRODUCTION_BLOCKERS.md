# PRODUCTION BLOCKERS - CRITICAL

## ⚠️ DO NOT GO LIVE UNTIL THESE ARE FIXED

### 1. POSITION VALIDATION (CRITICAL)
**Risk**: Could sell shares we don't own or attempt illegal short sales
```python
# MUST ADD to broker_gateway before ANY sell order:
positions = self.get_current_positions()
if side == 'SELL':
    if symbol not in positions or positions[symbol] < quantity:
        return {'success': False, 'error': f'Insufficient position: have {positions.get(symbol, 0)}, need {quantity}'}
```

### 2. KILL SWITCH (CRITICAL)
**Risk**: No way to stop trading in emergency
```python
# MUST IMPLEMENT in risk_manager:
def check_kill_switch():
    # Check file
    if os.path.exists('/etc/orion/kill_switch'):
        return True, "Kill switch file detected"
    # Check Redis
    if redis_client.get('orion:kill_switch') == '1':
        return True, "Kill switch activated in Redis"
    return False, None
```

### 3. HARDCODED SYMBOL BUG (CRITICAL)
**File**: afterhours_pegged_simulator.py, line 324
**Fix**: Change `self.client.create_stock_contract("SPY")` to `self.client.create_stock_contract(symbol)`

### 4. POSITION SIZE LIMITS (CRITICAL)
```python
# Add to risk checks:
MAX_POSITION_SIZE = {
    'default': 1000,
    'SPY': 5000,
    'QQQ': 3000
}
```

### 5. DAILY LOSS LIMIT (CRITICAL)
```python
# Track P&L and stop if exceeds limit
DAILY_LOSS_LIMIT = 5000  # $5,000
current_pnl = calculate_daily_pnl()
if current_pnl < -DAILY_LOSS_LIMIT:
    activate_kill_switch("Daily loss limit exceeded")
```

### 6. MARKETABLE LIMIT PRICING (HIGH)
**Current**: 2% slippage buffer
**Fix**: Use tighter spreads
```python
if side == 'BUY':
    ib_order.lmtPrice = round(last_price * 1.002, 2)  # 0.2% not 2%
else:
    ib_order.lmtPrice = round(last_price * 0.998, 2)  # 0.2% not 2%
```

### 7. ERROR LOGGING (HIGH)
Replace all bare `except:` with proper logging:
```python
except Exception as e:
    logger.error(f"Critical error in {function_name}: {e}", exc_info=True)
    # Send alert
    send_alert(f"CRITICAL: {e}")
    raise  # Don't swallow
```

### 8. CLEANUP HANGING ORDERS
Add startup cleanup:
```python
def cleanup_old_orders():
    for order_id in self.ib_client.order_statuses:
        if order['status'] in ['PreSubmitted', 'Submitted']:
            self.ib_client.cancel_order(order_id)
```

## TESTING CHECKLIST BEFORE LIVE

- [ ] Test kill switch activation
- [ ] Test position validation on SELL
- [ ] Test daily loss limit trigger
- [ ] Test with $1 orders first
- [ ] Run for 1 full day in paper mode
- [ ] Verify all P&L calculations
- [ ] Test during pre-market, regular, after-hours
- [ ] Test connection loss recovery
- [ ] Test partial fills
- [ ] Verify commission calculations match IB

## GRADUAL DEPLOYMENT PLAN

1. **Day 1-3**: Paper trading only, all features
2. **Day 4-7**: Live with $100 max per day
3. **Week 2**: Live with $1,000 max per day  
4. **Week 3**: Live with $5,000 max per day
5. **Week 4**: Full deployment with limits

## EMERGENCY CONTACTS

- Kill switch file: `/etc/orion/kill_switch`
- Kill switch Redis: `SET orion:kill_switch 1`
- Emergency stop: `pkill -f broker_gateway`
- IB TWS: Manually close all positions

## MONITORING REQUIREMENTS

- Real-time P&L dashboard
- Position monitor with alerts
- Error rate monitoring
- Latency tracking
- Order fill rate analysis

---

**REMEMBER: People's money and lives depend on this code. One bug could wipe out someone's life savings.**

**DO NOT GO LIVE WITHOUT:**
1. Position validation
2. Kill switch
3. Loss limits
4. Proper error handling
5. Full day of paper trading success