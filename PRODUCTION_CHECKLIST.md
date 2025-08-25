# ORION TRADING SYSTEM - PRODUCTION CHECKLIST

## 🎯 Pre-Launch Validation

### ✅ System Status Verified
- [x] **All 10 components operational**: OMS, Risk, SOR, Position Manager, Order Monitor, TCA, Alerts, Monitoring, Broker Gateway, Web Dashboard
- [x] **100% endpoint coverage**: 45+ API endpoints tested and validated
- [x] **Memory leak fixes**: Monitoring task cleanup implemented, stable memory usage
- [x] **Load testing passed**: 50+ concurrent orders handled successfully
- [x] **Algorithm validation**: URGENT, NORMAL, PATIENT strategies all operational

### ✅ Database Integration Confirmed
- [x] **MongoDB lifecycle complete**: 8 collections properly integrated
  - `signals` → `position_sizing` → `orders` → `risk_checks` → `order_adjustments` → `order_fills` → `tca_analysis` → `alerts`
- [x] **Real data validation**: 188 signals, 181 orders, 185 risk checks, 46 TCA analyses, 148 alerts (live data)
- [x] **Redis streaming**: Connected to real-time data stream (192.168.0.32:6379)
- [x] **Audit trail**: Complete order lifecycle tracking with timestamps and IDs

### ✅ UI & Algorithm Execution Ready
- [x] **Algorithm execution interface**: http://localhost:8080/algo-execution fully functional
- [x] **Live charts**: Real Alpaca data integration with trade overlays
- [x] **Real-time monitoring**: WebSocket updates, system health dashboard
- [x] **API integration**: Both UI and direct API execution methods operational
- [x] **Playwright UI tests**: All 4 essential UI tests passing (dashboard, algorithms, API, order placement)

## 🚀 Launch Procedure

### Step 1: Environment Preparation
```bash
# 1. Verify environment variables
echo "ALPACA_API_KEY: ${ALPACA_API_KEY:0:10}..." 
echo "MONGO_CONNECTION_STRING: ${MONGO_CONNECTION_STRING}"

# 2. Check system resources
df -h  # Disk space
free -h  # Memory
```

### Step 2: Start Core Services
```bash
# 1. Start trading server (all 10 components)
python3 complete_trading_server.py &
TRADING_PID=$!

# 2. Wait for initialization
sleep 10

# 3. Verify server is operational
curl http://localhost:8000/api/status

# 4. Start web dashboard
python3 trading_webapp.py &
WEBAPP_PID=$!

# 5. Verify webapp is operational  
curl http://localhost:8080/api/status
```

### Step 3: System Validation
```bash
# 1. Run complete system validation
python3 tests/complete_system_validation.py

# Expected: All 8 components pass (29/29 endpoints)

# 2. Test algorithm execution
python3 test_all_algorithms.py

# Expected: 3/3 algorithms working (100%)

# 3. Run Playwright UI tests (ESSENTIAL for production)
source tests/playwright_python/test_venv/bin/activate
python3 tests/playwright_python/simple_ui_test.py

# Expected: All 4 UI tests pass (dashboard, algorithms, API, order placement)

# 4. Alternative: Verify UI functionality via API
curl -X POST http://localhost:8080/api/execute-algo \
  -H "Content-Type: application/json" \
  -d '{"symbol":"DOGEUSD","side":"BUY","signal_strength":0.7,"urgency":"normal","strategy_id":"production_test"}'

# Expected: Order placed successfully
```

## 📊 Operational Monitoring

### Real-time Dashboard Access
```bash
# Primary interfaces
echo "Trading Dashboard: http://localhost:8080/"
echo "Algorithm Execution: http://localhost:8080/algo-execution"
echo "Live Charts: http://localhost:8080/charts" 
echo "Alert Management: http://localhost:8080/alerts-page"
```

### Health Check Endpoints
```bash
# System health monitoring
curl http://localhost:8000/api/monitoring/health     # Component health
curl http://localhost:8000/api/monitoring/metrics    # Performance metrics
curl http://localhost:8080/api/status                # Web interface status

# Trading system status
curl http://localhost:8000/api/status                # Trading server status
curl http://localhost:8000/api/account               # Alpaca account info
```

### Key Metrics to Monitor
- **Component Health**: All 10 services operational
- **Memory Usage**: <200MB stable
- **Response Times**: <2 seconds average
- **Order Success Rate**: >95%
- **Database Connections**: MongoDB and Redis stable

## 🎮 Algorithm Execution

### Available Execution Methods

**1. Web Interface (Recommended)**
```bash
# Navigate to algorithm execution interface
open http://localhost:8080/algo-execution

# Select algorithm and parameters:
# ⚡ URGENT (Aggressive Market) - <5 seconds fill
# ⚖️ NORMAL (Adaptive Limit) - 30-120 seconds fill  
# 🎣 PATIENT (Pegged) - 5-30 minutes fill
```

**2. Direct API Execution**
```bash
# Execute via API
curl -X POST http://localhost:8080/api/execute-algo \
  -H "Content-Type: application/json" \
  -d '{
    "symbol": "DOGEUSD",
    "side": "BUY",
    "signal_strength": 0.8,
    "urgency": "normal",
    "strategy_id": "manual_execution",
    "reason": "Manual trade via API"
  }'
```

**3. Trading Server Direct**
```bash
# Direct to trading server
curl -X POST http://localhost:8000/api/signal \
  -H "Content-Type: application/json" \
  -d '{
    "symbol": "SHIBUSDT", 
    "side": "SELL",
    "signal_strength": 0.6,
    "urgency": "patient",
    "strategy_id": "profit_taking",
    "reason": "Position reduction"
  }'
```

### Supported Trading Pairs
**Crypto (24/7 Trading)**:
- DOGEUSD (Primary test asset)
- SHIBUSDT (Micro-cap testing)
- ETHUSD (Large cap)
- BTCUSD (Market leader)
- SOLUSD (Alternative)

**Stocks (Market Hours)**:
- SPY, QQQ, AAPL (High volume)
- All US equities via Alpaca

## 🛡️ Safety Controls

### Triple Kill Switch System
```bash
# Method 1: File system (immediate)
touch /tmp/orion_kill_switch

# Method 2: Redis (distributed)
redis-cli -h 192.168.0.32 -p 6379 SET orion:kill_switch 1

# Method 3: API (logged)
curl -X POST http://localhost:8000/api/kill \
  -H "Content-Type: application/json" \
  -d '{"reason":"Emergency stop","operator":"production_manager"}'

# Verify kill switch status
curl http://localhost:8000/api/kill/status
```

### Risk Limits (Current Settings)
- **Daily loss limit**: £5,000
- **Max order size**: £50,000  
- **Max orders per symbol**: 5 concurrent
- **Position sizing**: £100 risk per trade (15% gap tolerance)
- **Daily trade limit**: 100 orders

### Emergency Procedures

**1. Immediate Trading Stop**
```bash
# Activate kill switch (stops all new orders)
touch /tmp/orion_kill_switch

# Verify all trading stopped
curl http://localhost:8000/api/kill/status
# Should show: "kill_switch_active": true
```

**2. Cancel All Open Orders**  
```bash
# Get active orders
curl http://localhost:8000/api/oms/active-orders

# Cancel specific order
curl -X POST http://localhost:8000/api/order/{order_id}/cancel

# Verify no active orders remain
curl http://localhost:8000/api/sor/active-executions
```

**3. System Shutdown**
```bash
# Graceful shutdown
kill $TRADING_PID
kill $WEBAPP_PID

# Verify processes stopped
ps aux | grep -E "(complete_trading_server|trading_webapp)"
```

## 📈 Performance Monitoring

### Resource Monitoring
```bash
# System resources
top -p $TRADING_PID  # Trading server CPU/memory
top -p $WEBAPP_PID   # Webapp CPU/memory

# Database performance
curl http://localhost:8000/api/monitoring/metrics | jq '.database_metrics'

# Trading metrics
curl http://localhost:8000/api/monitoring/metrics | jq '.trading_metrics'
```

### Order Flow Monitoring
```bash
# Real-time order status
watch -n 5 'curl -s http://localhost:8000/api/oms/active-orders | jq .sor_active_orders'

# Position changes
watch -n 10 'curl -s http://localhost:8000/api/positions/summary | jq .total_unrealized_pnl'

# Risk exposure
curl http://localhost:8000/api/risk/daily-exposure
```

### Alert Monitoring
```bash
# Check unacknowledged alerts
curl http://localhost:8080/api/alerts | jq '.alerts | length'

# Monitor system logs
curl http://localhost:8000/api/monitoring/logs?hours=1 | jq '.recent_logs[0:5]'
```

## 📊 Daily Operations

### Morning Startup Checklist
```bash
# 1. Check overnight alerts
curl http://localhost:8080/api/alerts | jq '.alerts[] | select(.acknowledged == false)'

# 2. Verify account status
curl http://localhost:8000/api/account | jq '{buying_power, portfolio_value}'

# 3. Check system health
curl http://localhost:8000/api/monitoring/health

# 4. Run system validation
python3 tests/complete_system_validation.py

# 5. Clear acknowledged alerts
curl -X POST http://localhost:8080/api/alerts/clear
```

### During Trading Hours
```bash
# Monitor key metrics every 30 minutes:

# 1. Active orders and fills
curl http://localhost:8000/api/oms/active-orders

# 2. Risk exposure  
curl http://localhost:8000/api/risk/daily-exposure

# 3. System performance
curl http://localhost:8000/api/monitoring/metrics | jq '{cpu_usage_pct, memory_usage_pct, uptime_seconds}'

# 4. P&L tracking
curl http://localhost:8000/api/positions/pnl
```

### End of Day Procedures
```bash
# 1. Generate daily summary
curl http://localhost:8000/api/daily-summary

# 2. Check final P&L
curl http://localhost:8000/api/positions/summary | jq '.total_unrealized_pnl'

# 3. Verify no stuck orders
curl http://localhost:8000/api/sor/active-executions

# 4. Review TCA performance
curl http://localhost:8000/api/tca/report?days=1

# 5. Check risk violations
curl http://localhost:8000/api/risk/violations?hours=24
```

## 🔧 Troubleshooting Guide

### Common Issues & Solutions

**1. High Memory Usage**
```bash
# Check for memory leaks
curl http://localhost:8000/api/monitoring/metrics | jq '.process_memory_mb'

# If >300MB, restart trading server:
kill $TRADING_PID
python3 complete_trading_server.py &
```

**2. Slow Response Times**
```bash
# Check system load
curl http://localhost:8000/api/monitoring/metrics | jq '.cpu_usage_pct'

# If >80%, check for stuck processes:
curl http://localhost:8000/api/sor/active-executions
```

**3. Database Connection Issues**
```bash
# Check MongoDB status
curl http://localhost:8000/api/monitoring/health | jq '.external_dependencies.mongodb'

# If unhealthy, check MongoDB service:
brew services list | grep mongodb
```

**4. Redis Stream Issues**
```bash
# Check Redis connection
curl http://localhost:8080/api/status | jq '.redis'

# Test Redis connectivity:
redis-cli -h 192.168.0.32 -p 6379 ping
```

**5. Orders Not Filling**
```bash
# Check Alpaca connection
curl http://localhost:8000/api/monitoring/health | jq '.external_dependencies.alpaca_api'

# Review order monitor status
curl http://localhost:8000/api/monitor/active
```

## 📋 Production Metrics Targets

### Performance Benchmarks
- **Order Latency**: Signal → Execution <100ms
- **API Response Time**: <2 seconds average
- **System Uptime**: >99.5% daily
- **Memory Usage**: <200MB steady state
- **CPU Usage**: <20% average

### Trading Performance
- **Algorithm Success Rate**: >95% order placement
- **Fill Rate**: >85% (depends on market conditions)
- **Risk Compliance**: 100% (no limit breaches)
- **Slippage**: <10 bps average (NORMAL/PATIENT algorithms)

### System Reliability
- **Component Health**: 100% (all 10 services operational)
- **Database Uptime**: 100% connectivity
- **Alert Response**: <30 seconds to acknowledgment
- **Kill Switch**: <5 seconds activation time

## 🎯 Multi-Day/Week Monitoring Strategy

### Week 1-2: Intensive Monitoring
- **Check frequency**: Every 30 minutes during market hours
- **Focus**: Order execution accuracy, system stability
- **Action items**: Log all anomalies, optimize parameters

### Week 3-4: Standard Monitoring  
- **Check frequency**: Every 2 hours during market hours
- **Focus**: Performance trends, risk metrics
- **Action items**: Weekly performance review, limit adjustments

### Month 1+: Maintenance Monitoring
- **Check frequency**: Daily morning/afternoon checks
- **Focus**: Long-term trends, system health
- **Action items**: Monthly comprehensive review, system optimization

---

## ✅ Final Production Readiness Confirmation

### All Systems Operational
- [x] **Complete trading server**: 10 components running
- [x] **Web dashboard**: Algorithm execution interface operational
- [x] **Database integration**: 8 MongoDB collections with complete lifecycle
- [x] **Real-time streaming**: Redis data integration (192.168.0.32:6379)
- [x] **Testing coverage**: 100% endpoint validation
- [x] **Load testing**: 50+ concurrent orders handled
- [x] **Memory optimization**: Leak fixes implemented and validated
- [x] **Safety systems**: Triple kill switch, comprehensive risk management
- [x] **Monitoring**: Real-time alerts, performance metrics, health checks

### Ready for Production Trading
The Orion Trading System is **production-ready** with comprehensive testing, real data integration, complete MongoDB lifecycle tracking, and robust safety controls. The system can handle multi-day/week operation with proper monitoring and maintenance procedures.