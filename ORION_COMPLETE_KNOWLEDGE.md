# 🧠 ORION TRADING SYSTEM - COMPLETE KNOWLEDGE BASE

## 📋 Table of Contents
1. [System Overview](#system-overview)
2. [Architecture Components](#architecture-components)
3. [Communication Flow](#communication-flow)
4. [Testing Methodology](#testing-methodology)
5. [The 10-Minute Oracle](#the-10-minute-oracle)
6. [HTTP API Testing](#http-api-testing)
7. [Lifecycle Tracking](#lifecycle-tracking)
8. [Known Issues & Solutions](#known-issues--solutions)
9. [Production Readiness](#production-readiness)
10. [Quick Commands](#quick-commands)

---

## 🎯 System Overview

### Purpose
Orion is a sophisticated algorithmic trading system using microservices architecture for executing proprietary trading strategies with comprehensive risk management and validation.

### Core Philosophy
- **Real and legitimate code** - No fake, no mock, real results only
- **Fail loud, not silent** - Every failure must be immediately visible
- **Integration over isolation** - Validation integrated into main workflow
- **Trace everything** - Complete lifecycle tracking with trace_id
- **Test with purpose** - Every test has specific expected outcomes

### Key Innovation: 10-Minute Oracle
TWS paper account sees 10-minute delayed prices while we see real-time prices via Alpaca. This creates a "time machine" effect where we can:
- Know exact prices TWS will see
- Predict fills with high accuracy
- Validate algorithm behavior perfectly
- Test with real market data

---

## 🏗️ Architecture Components

### Core Services

#### 1. Order Management Service (OMS)
**Location**: `services/oms/oms_service.py`
**Port**: 8000
**Purpose**: Central gateway for all orders
**Key Features**:
- Receives trade signals via HTTP API
- Creates orders with trace_id tracking
- Position sizing based on signal strength
- Redis pub/sub integration
- MongoDB persistence
- Lifecycle callback support

#### 2. Risk Manager
**Location**: `services/risk_manager/risk_service.py` & `risk_manager_redis.py`
**Port**: 8005
**Purpose**: Independent safety validation
**Key Features**:
- Position limits enforcement
- Daily loss limit tracking
- Price sanity checks
- Kill switch capability
- Risk profiles (standard, small_cap, penny_stock)
- MongoDB tracking

#### 3. Smart Order Router (SOR)
**Location**: `services/sor/sor_service.py` & `sor_redis.py`
**Purpose**: Execution strategy selection
**Key Features**:
- Strategy selection based on order_type_hint
- Real-time price fetching from Alpaca
- TWS delayed price calculation
- IB algo order creation
- Multiple execution strategies

#### 4. Broker Gateway
**Location**: `services/broker_gateway/broker_gateway_redis.py`
**Purpose**: IBKR API integration
**Port**: TWS on 4001 (paper)
**Key Features**:
- IBKR connection management
- Order placement and monitoring
- Fill tracking
- Event publishing
- Cancel request handling (subscribes to `orion:cancel_requests`)
- Timeout integration

#### 5. Position Manager
**Location**: `services/position_manager/position_manager.py`
**Purpose**: Real-time portfolio tracking
**Key Features**:
- Position aggregation
- P&L calculation
- Risk exposure monitoring

#### 6. Lifecycle Tracker
**Location**: `services/monitoring/lifecycle_tracker.py`
**Port**: 8007
**Purpose**: Complete order lifecycle tracking
**Key Features**:
- Trace_id monitoring
- MongoDB document aggregation
- Completion callbacks
- HTTP API for status queries
- Automatic timeout handling

#### 7. Alpaca Market Data Service
**Location**: `services/market_data/alpaca_market_data.py`
**Port**: 8006
**Purpose**: Real-time and historical market data
**Key Features**:
- SIP feed for reliable data
- get_delayed_price() for TWS delay simulation
- Real-time quotes and trades
- Historical bar data

#### 8. Order Timeout Manager
**Location**: `services/broker_gateway/order_timeout_manager.py`
**Purpose**: Auto-cancel orders that exceed time limits
**Key Features**:
- Strategy-specific timeouts (MARKETABLE_LIMIT: 60s, ADAPTIVE: 120-600s, VWAP/TWAP: 900s)
- Monitors active orders via Redis events
- Publishes cancel requests on timeout
- Integrated with broker gateway

### Execution Strategies

#### IB Algo Strategies (`services/sor/ib_algo_strategies.py`)
1. **MarketableLimit**: Aggressive limit for immediate fills (95%+ fill rate)
2. **AdaptiveAlgo**: Patient/Normal/Urgent modes with dynamic price caps
3. **VWAPStrategy**: Volume-weighted average price execution
4. **TWAPStrategy**: Time-weighted average price
5. **PeggedToMidpoint**: Tracks bid/ask midpoint
6. **PeggedToBenchmark**: Follows reference price

### Price Cap Strategy (Critical for Fills)
```python
# TWS sees delayed prices, so we must be aggressive
if urgency == "Urgent":
    max_price = tws_ask * 1.08  # 8% above TWS ask
elif urgency == "Normal":
    max_price = tws_ask * 1.05  # 5% above
else:  # Patient
    max_price = tws_ask * 1.03  # 3% above
```

---

## 📡 Communication Flow

### Redis Pub/Sub Architecture
All services communicate via Redis channels (replaced Kafka):

1. **orion:signals** → OMS receives external signals
2. **orion:order_intents** → OMS → Risk Manager
3. **orion:risk_checked_orders** → Risk Manager → SOR
4. **orion:execution_orders** → SOR → Broker Gateway
5. **orion:broker_events** → Broker Gateway → All services
6. **orion:portfolio_updates** → Position Manager → Risk Manager

### Order Flow with Trace ID
```
1. HTTP Request → OMS
   - Generate/use trace_id
   - Create order document
   - Publish to order_intents

2. Risk Manager validates
   - Check limits with trace_id
   - Publish to risk_checked_orders

3. SOR decides strategy
   - Fetch real-time price (Alpaca)
   - Calculate TWS delayed price
   - Create IB algo order
   - Publish to execution_orders

4. Broker Gateway executes
   - Place with IBKR
   - Monitor fills
   - Publish broker_events

5. Lifecycle Tracker monitors
   - Aggregate all documents
   - Trigger callback when complete
```

---

## 🧪 Testing Methodology

### HTTP-Based Testing (Current Approach)

#### Test Script: `test_algo_http.py`
```python
# Test single algorithm with complete lifecycle
python test_algo_http.py SPY BUY MARKETABLE_LIMIT

# Outputs:
# - Order creation confirmation
# - Real-time status updates
# - Complete lifecycle analysis
# - Fill rates and timing
# - Risk check results
# - Oracle predictions
```

#### Bash Testing: `http_test_algo.sh`
```bash
# Quick command-line testing
./http_test_algo.sh AAPL SELL ADAPTIVE

# Uses curl to:
# - Send order with trace_id
# - Monitor execution
# - Fetch complete lifecycle
```

### Lifecycle Analysis
Every test provides comprehensive analysis:
- **Overall Results**: Final status, document count
- **Fill Information**: Price, quantity, fill rate
- **Timing Analysis**: Execution speed vs strategy expectations
- **Strategy Validation**: Confirms behavior matches strategy type
- **Risk Checks**: Shows all risk validations
- **Oracle Predictions**: Accuracy of fill predictions
- **Document Breakdown**: All MongoDB collections touched

---

## 🔮 The 10-Minute Oracle

### How It Works
1. **TWS Paper Account**: Sees 10-minute delayed prices
2. **Alpaca Real-Time**: We see current market prices
3. **Historical Fetch**: Get exact price from 10 minutes ago
4. **Perfect Prediction**: Know what TWS will see and react to

### Implementation
```python
# In alpaca_market_data.py
def get_delayed_price(symbol: str, delay_minutes: int = 10):
    """Get actual price from N minutes ago"""
    # Fetch 1-minute bars from 10 minutes ago
    # This is EXACTLY what TWS sees
    
# In ib_algo_strategies.py
if market_context.get("tws_delayed_price"):
    # Use actual TWS prices, not guesses
    tws_bid = market_context["tws_delayed_price"]["bid"]
    tws_ask = market_context["tws_delayed_price"]["ask"]
```

### Oracle Validation
- Predict fill based on next 10 minutes of price action
- Store prediction in MongoDB
- Compare actual result with prediction
- Track accuracy over time (target: >90%)

---

## 📊 HTTP API Testing

### Endpoints

#### OMS (Port 8000)
```bash
# Send trade signal
POST /api/v1/signal
{
    "trace_id": "uuid",
    "strategy_id": "TEST",
    "symbol": "SPY",
    "side": "BUY",
    "signal_strength": 0.8,
    "order_type_hint": "MARKETABLE_LIMIT"
}

# Get order status
GET /api/v1/orders/{order_id}

# List recent orders
GET /api/v1/orders?limit=20

# Cancel order
POST /api/v1/orders/{order_id}/cancel
```

#### Risk Manager (Port 8005)
```bash
# Health check
GET /health

# Get risk profiles
GET /api/v2/profiles

# Check risk status
GET /api/v2/status
```

#### Lifecycle Tracker (Port 8007)
```bash
# Start tracking
POST /api/v1/track
{
    "trace_id": "uuid",
    "callback_url": "http://...",
    "timeout_seconds": 300
}

# Get status
GET /api/v1/status/{trace_id}

# Get complete lifecycle
GET /api/v1/lifecycle/{trace_id}
```

---

## 🔄 Lifecycle Tracking

### Trace ID System
Every order has a unique trace_id that follows it through the entire system:
- Created at signal generation
- Passed through all services
- Stored in all MongoDB documents
- Used for lifecycle aggregation

### Lifecycle Aggregation
The Lifecycle Tracker service:
1. Monitors active trace_ids
2. Checks MongoDB collections for updates
3. Detects when orders complete
4. Aggregates all related documents
5. Triggers HTTP callbacks with full data

### MongoDB Collections Tracked
- `orders` - Main order records
- `trade_lifecycles` - Complete trade history
- `risk_checks` - Risk validation results
- `execution_plans` - SOR decisions
- `broker_events` - IBKR events
- `fills` - Execution fills
- `oracle_predictions` - Fill predictions
- `oracle_validations` - Prediction accuracy

---

## ⚠️ Already Implemented Features (DO NOT RECREATE)

The following features are ALREADY implemented in the system:

1. **Market Hours Validation** - In `risk_manager` with session checks
2. **Order Status Propagation** - `monitoring/active_monitor.py` handles real-time updates  
3. **Circuit Breaker** - Risk manager has kill switch and failure tracking
4. **Cancel Order Logic** - Now in `broker_gateway_redis.py` (subscribes to cancel_requests)
5. **Order Timeout/Auto-Cancel** - `order_timeout_manager.py` with strategy-specific timeouts
6. **Lifecycle Tracking** - Complete with callbacks via `lifecycle_tracker.py`
7. **10-Minute Oracle** - Alpaca delayed price fetching in `alpaca_market_data.py`
8. **Redis Pub/Sub** - All services use Redis channels (replaced Kafka)
9. **Trace ID System** - End-to-end tracking through all services
10. **MongoDB Auth** - Credentials in .env, loaded by shared/config.py

## 🔧 Known Issues & Solutions

### Issue 1: Low Fill Rates
**Problem**: Initial testing showed 31.2% fill rate
**Root Cause**: Not accounting for TWS delayed prices properly
**Solution**: 
```python
# Fetch actual delayed price from Alpaca
delayed_price = alpaca.get_delayed_price("SPY", delay_minutes=10)
# Use this for price caps, not guesses
```

### Issue 2: MongoDB Authentication
**Problem**: Authentication failures
**Solution**: Credentials are in .env file
```bash
MONGO_CONNECTION_STRING=mongodb://admin:password@localhost:27017/
```

### Issue 3: Import Errors
**Problem**: alpaca_trade_api import fails
**Solution**: Use alpaca-py instead
```python
from alpaca.data import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
```

### Issue 4: Service Organization
**Problem**: Essential code mixed with temp scripts in root
**Solution**: 
- Essential code goes in service folders
- Temp scripts and entry points in root
- Examples in example/ folder

### Issue 5: MongoDB Auth with Pydantic
**Problem**: pydantic_settings not loading MONGO_USERNAME/PASSWORD from .env
**Solution**: Direct os.getenv() in property method
```python
@property
def connection_string(self) -> str:
    import os
    conn_str = os.getenv("MONGO_CONNECTION_STRING")
    if conn_str:
        return conn_str
    return f"mongodb://{self.host}:{self.port}/"
```

### Issue 6: Risk Manager Import
**Problem**: risk_manager_redis.py importing non-existent EnhancedRiskManager
**Solution**: Import from risk_service.py instead
```python
from services.risk_manager.risk_service import RiskManager
```

### Issue 7: TWS Port
**Problem**: Using wrong port for TWS
**Solution**: TWS paper trading is on port 4001

---

## ✅ Production Readiness

### Current Status
- ✅ HTTP API testing implemented
- ✅ Trace ID tracking throughout system
- ✅ Lifecycle aggregation working
- ✅ Callback mechanism implemented
- ✅ Real Alpaca data with SIP feed
- ✅ Actual TWS delayed price fetching
- ✅ Redis pub/sub replacing Kafka
- ✅ Example documentation created

### Performance Targets
| Metric | Target | Current |
|--------|--------|---------|
| Fill Rate (MARKETABLE_LIMIT) | >95% | Testing |
| Fill Rate (ADAPTIVE) | >85% | Testing |
| Oracle Prediction Accuracy | >90% | Testing |
| Risk Check Pass Rate | >99% | ✅ |
| Lifecycle Tracking | 100% | ✅ |
| Execution Time (Urgent) | <10s | Testing |

### Testing Checklist
- [ ] 100 successful HTTP tests
- [ ] 1000 trades with lifecycle tracking
- [ ] Oracle accuracy validated >90%
- [ ] All strategies tested
- [ ] Slippage analysis complete
- [ ] Risk limits verified
- [ ] Kill switch tested
- [ ] Callback mechanism verified

---

## 🚀 Quick Commands

### Start Everything
```bash
# Start all services with logging
./start_services.sh

# Services started:
# - MongoDB & Redis
# - OMS (8000)
# - Risk Manager (8005)
# - SOR
# - Broker Gateway
# - Position Manager
# - Lifecycle Tracker (8007)
# - Monitoring services
```

### Test Trading Algorithms
```bash
# Python test script (recommended)
python test_algo_http.py SPY BUY MARKETABLE_LIMIT
python test_algo_http.py AAPL BUY ADAPTIVE
python test_algo_http.py QQQ SELL VWAP

# Bash script
./http_test_algo.sh MSFT BUY PEGGED_TO_MIDPOINT

# Direct curl
curl -X POST http://localhost:8000/api/v1/signal \
  -H "Content-Type: application/json" \
  -d '{"trace_id":"test-123","symbol":"SPY","side":"BUY","signal_strength":0.8,"order_type_hint":"MARKETABLE_LIMIT","strategy_id":"TEST"}'
```

### Monitor Progress
```bash
# Check service health
curl http://localhost:8000/health
curl http://localhost:8005/health
curl http://localhost:8007/health

# View logs
tail -f logs/*.log

# Check specific lifecycle
curl http://localhost:8007/api/v1/lifecycle/{trace_id}

# MongoDB queries
mongo mongodb://admin:gapmining123@localhost:27017/
> use orion
> db.orders.find().sort({created_at: -1}).limit(5)
> db.trade_lifecycles.find({trace_id: "xxx"})

# Redis monitoring
redis-cli
> PUBSUB CHANNELS
> SUBSCRIBE orion:broker_events
```

### Emergency Commands
```bash
# Stop all services
pkill -f 'python.*(service|manager|monitor)'

# Cancel all TWS orders
python -c "
from ib_insync import IB
ib = IB()
ib.connect('127.0.0.1', 4001, clientId=999)
ib.reqGlobalCancel()
"

# Clear test data
mongo mongodb://admin:gapmining123@localhost:27017/
> use orion
> db.orders.drop()
> db.trade_lifecycles.drop()

# Reset Redis
redis-cli FLUSHDB
```

---

## 📈 Strategy Performance Expectations

### By Strategy Type
| Strategy | Fill Rate | Execution Time | Use Case |
|----------|-----------|----------------|----------|
| MARKETABLE_LIMIT | 95%+ | <10s | Urgent fills |
| ADAPTIVE_URGENT | 90%+ | <20s | Fast execution |
| ADAPTIVE_NORMAL | 85%+ | <30s | Balanced |
| ADAPTIVE_PATIENT | 75%+ | <60s | Price improvement |
| VWAP | 80%+ | 30-300s | Large orders |
| TWAP | 85%+ | 30-300s | Time distribution |
| PEGGED_TO_MIDPOINT | 70%+ | Variable | Passive execution |

### By Market Conditions
| Condition | Success Rate | Notes |
|-----------|--------------|-------|
| Normal Market | 95%+ | Standard volatility |
| High Volatility | 90%+ | Wider spreads |
| Low Liquidity | 85%+ | Smaller fills |
| Market Close | 93%+ | EOD acceleration |

---

## 🎯 Critical Insights

1. **Real Data Only**: "no fake, no mock.. real and legitimate code and results"

2. **Pull Historical Data**: Don't guess prices - "just pull 10min of historical data.. you will get the price!!!"

3. **Use SIP Feed**: More reliable than IEX - "use sip as feed"

4. **Integration Over Isolation**: "validation integrated into main workflow" - not separate

5. **HTTP Over Complex**: "all test codes that you create url curl or http please"

6. **Organize Code**: "all codes that are essential should go in folders"

7. **One at a Time**: Test "one algo at a time with detailed analysis"

8. **Trace Everything**: Every order needs trace_id for complete tracking

9. **Callback on Completion**: Notify when trades complete with all data

10. **Virtual Environment**: Always "use the correct venv"

---

## 🔮 Next Steps

### Immediate
1. Run comprehensive HTTP tests for all strategies
2. Validate oracle predictions match reality
3. Analyze fill rates and timing

### This Week
1. Complete 1000 trades with lifecycle tracking
2. Achieve >95% fill rate for MARKETABLE_LIMIT
3. Verify all strategies behave as expected

### Before Production
1. Pass all performance targets
2. Complete slippage analysis
3. Test kill switch and emergency procedures
4. Document any remaining issues

---

## 📁 Project Structure

```
Orion/
├── services/               # Core microservices
│   ├── oms/               # Order Management Service
│   ├── risk_manager/      # Risk validation
│   ├── sor/               # Smart Order Router
│   ├── broker_gateway/    # IBKR integration
│   ├── position_manager/  # Portfolio tracking
│   ├── market_data/       # Alpaca data service
│   └── monitoring/        # Lifecycle tracker, monitors
├── shared/                # Shared utilities
│   ├── config.py         # Configuration management
│   └── models.py         # Data models
├── example/              # Documentation and examples
│   └── README.md         # Workflow examples
├── logs/                 # Service logs
├── test_algo_http.py     # Main HTTP test script
├── http_test_algo.sh     # Bash test script
├── start_services.sh     # Service startup script
└── .env                  # Environment configuration
```

---

*Last Updated: 2025-08-08*
*System Version: Orion v3.0*
*Architecture: Microservices with Redis Pub/Sub*
*Testing: HTTP API with Lifecycle Tracking*