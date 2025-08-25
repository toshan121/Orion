# 🚀 ORION MARKET REPLAY & STRESS TESTING GUIDE

## ✨ The Magic: ZERO Changes to Your Algo Code!

Your existing algos work EXACTLY as they are. We use a minimal socket redirect that makes your algo connect to our simulated gateway instead of real IB, but your algo has no idea!

## 🎯 Quick Start (30 seconds)

### Terminal 1: Start the Simulator
```bash
cd /Users/toshan/PycharmProjects/Orion
./run_stress_test.sh
```

### Terminal 2: Run YOUR Existing Algo
```bash
export IB_REDIRECT=TRUE
python your_existing_algo.py  # NO CHANGES NEEDED!
```

That's it! Your algo now trades against the simulator thinking it's real IB.

## 🔧 How It Works

1. **Minimal Socket Patch**: We intercept `socket.connect()` calls
2. **Selective Redirect**: Only IB ports (7496, 7497, 4001, 4002) are redirected
3. **Everything Else Normal**: All other network traffic unchanged
4. **Your Algo Unchanged**: Uses normal `ibapi` - no modifications needed

## 📊 What You Can Test

### 1. Stress Test Scenarios
- High-frequency order placement
- Massive order volumes
- Rapid cancellations
- Kill switch activation
- Network failures
- Partial fills
- Slippage scenarios

### 2. Market Conditions
- Volatile markets (adjustable volatility)
- Wide spreads
- Low liquidity
- Gap moves
- News events
- Circuit breakers

### 3. Execution Quality
- Fill rates (configurable 0-100%)
- Slippage (configurable basis points)
- Partial fills (configurable probability)
- Rejection scenarios
- Latency simulation

## ⚙️ Configuration

Set these environment variables BEFORE running your algo:

```bash
# Core Settings
export IB_REDIRECT=TRUE           # Enable redirect to simulator
export IB_SIM_PORT=4001           # Simulator port

# Execution Parameters
export SIM_FILL_PROB=0.95         # 95% fill probability
export SIM_SLIPPAGE_BPS=2.0       # 2 basis points slippage
export SIM_PARTIAL_FILL=0.3       # 30% chance of partial fills
export SIM_REPLAY_SPEED=10.0      # 10x speed replay
```

## 🧪 Test Your Specific Algos

### Test Order Splitting Logic
```python
# Just run your existing order splitter!
export IB_REDIRECT=TRUE
python services/order_management/order_splitter.py
```

### Test Risk Management
```python
# Run your risk manager against extreme scenarios
export IB_REDIRECT=TRUE
export SIM_VOLATILITY=HIGH
python services/risk_management/risk_manager.py
```

### Test Kill Switch
```python
# Test emergency scenarios
export IB_REDIRECT=TRUE
python EMERGENCY_KILL_ALL.py
```

## 📈 Market Data Options

### 1. Synthetic Data (Default)
- Generates realistic price movements
- Configurable volatility
- Multiple symbols simultaneously

### 2. Historical Replay
```bash
export REPLAY_FILE=/path/to/market_data.jsonl
export SIM_REPLAY_SPEED=10.0  # 10x speed
```

### 3. Real-time from Kafka/Redis
- Subscribe to live streams
- Replay production data
- Test with actual market conditions

## 🎯 Example: Full Integration Test

```python
#!/usr/bin/env python3
# test_my_algo.py

import os
import time

# Enable simulator redirect
os.environ['IB_REDIRECT'] = 'TRUE'
os.environ['SIM_FILL_PROB'] = '0.90'  # 90% fills
os.environ['SIM_SLIPPAGE_BPS'] = '5.0'  # 5 bps slippage

# Import YOUR unchanged algo
from services.broker_gateway.ib_client import IBClient
from services.order_management.order_lifecycle import OrderLifecycleManager
from services.risk_management.pre_trade_risk import PreTradeRiskChecker

# Run your algo exactly as normal
client = IBClient()
client.connect_and_run("127.0.0.1", 7497, 1)  # Redirects to simulator!

# Your trading logic - completely unchanged
lifecycle = OrderLifecycleManager(client)
risk_checker = PreTradeRiskChecker()

# Place orders, run strategies, etc.
# It all works against the simulator!
```

## 🔍 Monitoring & Statistics

The simulator provides real-time statistics:

```python
# Get execution statistics
stats = sim_gateway.get_statistics()
print(f"Orders: {stats['total_orders']}")
print(f"Filled: {stats['filled']}")
print(f"Slippage: {stats['avg_slippage_bps']} bps")
print(f"Positions: {stats['positions']}")
```

## 🚨 Safety Features

1. **Instant Disable**: `export IB_REDIRECT=FALSE` to go back to real IB
2. **No Code Changes**: Your algo code remains untouched
3. **Selective Redirect**: Only IB connections affected
4. **Production Safe**: Can run real and simulated side-by-side

## 📊 Slippage Analysis Integration

The simulator integrates with our SlippageAnalyzer:

```python
from slippage_analyzer import SlippageAnalyzer

analyzer = SlippageAnalyzer()
metrics = analyzer.analyze_execution({
    'symbol': 'SPY',
    'side': 'BUY',
    'quantity': 10000,
    'fill_price': 630.50,
    # ... execution details
})

print(f"Total Slippage: {metrics.total_slippage_bps} bps")
print(f"Cost: ${metrics.total_slippage_dollars}")
```

## 🎬 Production Workflow

### Development
```bash
export IB_REDIRECT=TRUE
# Test with simulator
```

### Staging
```bash
export IB_REDIRECT=TRUE
export IB_SIM_PORT=4002  # Different port for staging
# Run integration tests
```

### Production
```bash
# No export - uses real IB
python your_algo.py
```

## 💡 Pro Tips

1. **Start Simple**: Test basic orders first, then add complexity
2. **Vary Parameters**: Test different fill rates and slippage
3. **Test Failures**: Set fill probability to 0 to test rejections
4. **Monitor Redis**: Watch the Redis channels for market data flow
5. **Check Logs**: Both your algo and simulator log everything

## 🆘 Troubleshooting

### Algo Can't Connect
- Check simulator is running: `ps aux | grep simulated_ib`
- Verify redirect enabled: `echo $IB_REDIRECT` should show TRUE
- Check port: Default is 4001

### No Market Data
- Verify Redis is running: `redis-cli ping`
- Check data generation in simulator logs
- Ensure symbols are configured

### Orders Not Filling
- Check fill probability setting
- Verify market data is flowing
- Check order type compatibility

## 🎯 The Bottom Line

You can now:
1. ✅ Test your algos with ZERO code changes
2. ✅ Simulate any market condition
3. ✅ Replay historical scenarios
4. ✅ Stress test at 10x speed
5. ✅ Validate slippage models
6. ✅ Test emergency scenarios
7. ✅ Run side-by-side with production

All without touching a single line of your algo code!

## 🚀 Start Testing Now!

```bash
# Terminal 1
./run_stress_test.sh

# Terminal 2
export IB_REDIRECT=TRUE
python your_algo.py  # Just works!
```

**Remember**: Your algo has NO IDEA it's not talking to real IB. That's the beauty of this approach - complete transparency with zero code changes!