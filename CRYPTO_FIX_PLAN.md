# CRYPTO FIX PLAN - Handle Integer Limitation

## THE PROBLEM
- Alpaca paper account requires INTEGER quantities for crypto
- Can't buy 0.001 BTC, must buy 1+ BTC
- BTC is $117,000+ so we can't test with real quantities
- BUT we need crypto for weekend testing when stocks are closed

## THE SOLUTION

### 1. NOTIONAL VALUE APPROACH (Recommended)
Instead of quantity-based orders, use NOTIONAL orders:
```python
if is_crypto:
    # Use notional order (dollar amount)
    order_data = MarketOrderRequest(
        symbol=symbol,
        notional=100,  # Buy $100 worth
        side=OrderSide.BUY,
        time_in_force=TimeInForce.GTC  # Good til canceled for crypto
    )
else:
    # Regular quantity order for stocks
    order_data = LimitOrderRequest(
        symbol=symbol,
        qty=quantity,
        side=OrderSide.BUY,
        limit_price=limit_price,
        time_in_force=TimeInForce.DAY
    )
```

### 2. IMPLEMENTATION STEPS

1. **Detect Crypto Symbols**
   ```python
   def is_crypto_symbol(symbol: str) -> bool:
       return symbol.endswith('USD') and symbol not in ['SPY', 'QQQ']
   ```

2. **Modify Order Placement**
   - For crypto: Use notional orders ($100-$500 test amounts)
   - For stocks: Keep existing quantity logic

3. **Adjust Position Sizing**
   - Crypto: Calculate based on dollar amount
   - Stocks: Calculate based on shares

4. **Fix Time In Force**
   - Crypto: Use GTC (Good Till Canceled) 
   - Stocks: Use DAY

## VERIFICATION PLAN

1. **Test Crypto Order Placement**
   - Place $100 BTC order
   - Verify it executes
   - Check actual quantity received

2. **Test Stock Order Still Works**
   - Place SPY order with quantity
   - Verify normal behavior unchanged

3. **Test Mixed Portfolio**
   - Have both crypto and stock positions
   - Verify both work correctly

## CODE CHANGES NEEDED

### File: clean_stock_server.py

1. **Update CleanOMS.process_signal()**
   - Don't skip crypto
   - Use notional for crypto

2. **Update CleanSOR.route_order()**
   - Detect crypto
   - Use appropriate order type

3. **Update position sizing logic**
   - Handle fractional positions from notional orders

## REAL TESTS TO CREATE

1. **test_crypto_notional_orders.py**
   - Test placing notional crypto orders
   - Verify execution
   - Check position tracking

2. **test_crypto_weekend_trading.py**
   - Verify crypto trades on weekends
   - Test all algorithms with crypto
   - Verify real-time data

3. **test_mixed_portfolio.py**
   - Test having both crypto and stocks
   - Verify position calculations
   - Test risk management

## SUCCESS CRITERIA

✅ Crypto orders execute on weekends
✅ Stock orders still work normally
✅ No hardcoded hacks or multipliers
✅ All tests pass with REAL execution
✅ Position tracking accurate for both