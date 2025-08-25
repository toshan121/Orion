# Orion Trading System - Daily Operations Guide

## Quick Start - Run All Day Trading

### 1. Start Trading Services (One Command)
```bash
./start_trading.sh
```

This will:
- Kill any zombie processes
- Start broker gateway with MongoDB
- Begin executing trades throughout the day
- Generate reports automatically

### 2. Monitor Trading
```bash
# Watch live trades
tail -f broker_gateway.log

# Check positions
python verify_mongodb_trades.py

# Generate interim report
python generate_recent_trades_report.py
```

### 3. End of Day Report
```bash
# Generate full daily report
python oracle/intelligent_oracle_cli.py report

# Or generate recent session report
python generate_recent_trades_report.py
```

## Trading Configuration

### Stock Universe
The system trades a mix of liquid and illiquid stocks:

**Liquid Stocks (High Volume)**
- SPY - SPDR S&P 500 ETF
- QQQ - Invesco QQQ Trust
- AAPL - Apple Inc.
- NVDA - NVIDIA Corporation
- TSLA - Tesla Inc.

**Illiquid Stocks (Low Volume)**
- ARCC - Ares Capital Corporation
- STAG - STAG Industrial Inc.
- PSEC - Prospect Capital Corporation
- MAIN - Main Street Capital
- GAIN - Gladstone Investment

### Algorithm Rotation
The system cycles through all algorithms:
1. **IB_MARKETABLE_LIMIT** - Fast execution
2. **IB_PEGGED** - Price improvement
3. **IB_ADAPTIVE** - Smart execution
4. **IB_SMART** - Best routing
5. **IB_PREMARKET** - Extended hours

### Trading Schedule

**Pre-Market (4:00 AM - 9:30 AM ET)**
- Lower frequency trading
- Focus on liquid stocks
- Uses MARKETABLE_LIMIT for extended hours

**Regular Hours (9:30 AM - 4:00 PM ET)**
- Full algorithm rotation
- Mix of liquid and illiquid stocks
- Higher trading frequency

**After-Hours (4:00 PM - 8:00 PM ET)**
- Limited trading
- Liquid stocks only
- Dynamic pegged orders

## Daily Operations Checklist

### Morning Startup (Before 9:30 AM)
- [ ] Ensure TWS is logged in to paper account
- [ ] Check API settings (Port 7497)
- [ ] Run `./start_trading.sh`
- [ ] Verify broker gateway connected
- [ ] Check initial positions

### During Trading Hours
- [ ] Monitor for errors in logs
- [ ] Check fill rates periodically
- [ ] Verify MongoDB is saving trades
- [ ] Watch for risk limit violations

### End of Day (After 4:00 PM)
- [ ] Generate daily report
- [ ] Review P&L and metrics
- [ ] Check for any failed trades
- [ ] Verify all positions reconciled

## Automated Trading Script

The `run_all_day_trading.py` script:
- Executes trades every 5-10 minutes
- Rotates through all algorithms
- Balances BUY/SELL orders
- Includes both liquid and illiquid stocks
- Handles market hours appropriately
- Saves all trades to MongoDB

## Reports

### Real-Time Monitoring
```bash
# Current positions
redis-cli GET orion:positions

# Recent orders
redis-cli --scan --pattern "orion:orders:*" | head -20

# System health
ps aux | grep broker_gateway
```

### Daily Report Contents
- Total trades executed
- Fill rate by algorithm
- P&L breakdown
- Commission analysis
- Risk metrics
- System health score
- Production readiness assessment

### MongoDB Storage
All reports are saved to MongoDB:
- Collection: `daily_reports`
- Document ID: `daily_report_YYYYMMDD`
- Includes full metrics and LLM analysis

## Safety Features

### Active During Trading
- ✅ Position validation before SELL
- ✅ Max order size: 100 shares
- ✅ Daily loss limit: $5,000
- ✅ Kill switch monitoring
- ✅ Zombie process cleanup

### Emergency Stop
```bash
# Activate kill switch
touch /tmp/orion_kill_switch

# Stop all trading
pkill -f broker_gateway
pkill -f run_all_day_trading
```

## Troubleshooting

### Common Issues

**IB Connection Lost**
```bash
python kill_ib_zombies.py
./start_trading.sh
```

**MongoDB Authentication Failed**
- Check MONGO_CONNECTION_STRING in .env
- Verify credentials: admin/gapmining123

**Low Fill Rate**
- Check market hours
- Verify TWS is connected
- Review algorithm selection

**Positions Don't Match**
```bash
# Reconcile with IB
python services/broker_gateway/broker_gateway_redis.py
# Check positions in log output
```

## Performance Metrics

### Expected Daily Results
- **Trades**: 100-200 per day
- **Fill Rate**: >95% for liquid, >80% for illiquid
- **Algorithms**: All 5 tested daily
- **Commission**: ~$1 per trade
- **System Uptime**: >99%

### Key Performance Indicators
1. **Fill Rate** - Target >90%
2. **Execution Time** - Target <5 seconds
3. **Risk Violations** - Target 0
4. **System Errors** - Target <5 per day

## Production Readiness Criteria

Before going live:
- [ ] 5 consecutive days with >90% fill rate
- [ ] All algorithms tested successfully
- [ ] No critical errors
- [ ] Daily reports generating correctly
- [ ] Risk limits never exceeded
- [ ] Positive or neutral P&L trend

## Contact & Support

### Log Locations
- Broker Gateway: `broker_gateway.log`
- Trading Script: `all_day_trading.log`
- Daily Reports: `reports/daily_report_*.md`
- MongoDB Logs: Check system logs

### Critical Files
- `.env` - Environment configuration
- `CLAUDE.md` - System documentation
- `start_trading.sh` - Main startup script
- `run_all_day_trading.py` - Trading engine

---

*Remember: This is paper trading. Always verify TWS is on paper account before starting.*