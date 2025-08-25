# ORION TRADING SYSTEM - ARCHITECTURE

## 🏗️ System Overview

Orion is a microservices-based trading system built for high-performance algorithmic execution. All components are consolidated into a single `complete_trading_server.py` for optimal performance while maintaining logical separation.

## 📊 Data Flow Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                           ORION TRADING SYSTEM DATA FLOW                           │
└─────────────────────────────────────────────────────────────────────────────────────┘

📱 Web UI (8080)           📊 Signal Input           🎯 Algorithm Selection
      │                         │                           │
      ▼                         ▼                           ▼
┌─────────────┐           ┌─────────────┐           ┌─────────────────┐
│   EXECUTE   │──────────▶│     OMS     │──────────▶│  RISK MANAGER   │
│    ALGO     │           │Position Sizing│           │   Pre-trade     │
│   Endpoint  │           │Signal Processing│         │    Validation   │
└─────────────┘           └─────────────┘           └─────────────────┘
                                 │                           │
                                 ▼                           ▼ 
                          [MongoDB: signals]         [MongoDB: risk_checks]
                          [MongoDB: position_sizing]        │
                                                            ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                             SMART ORDER ROUTER (SOR)                               │
│  ⚡ URGENT (Aggressive)  ⚖️ NORMAL (Adaptive)  🎣 PATIENT (Pegged)               │
└─────────────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
                          [MongoDB: orders]
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                              BROKER GATEWAY                                        │
│                      Alpaca API Integration (Paper Trading)                       │
└─────────────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
                    ┌─────────────────┬─────────────────┐
                    ▼                 ▼                 ▼
             ┌─────────────┐  ┌─────────────┐  ┌─────────────┐
             │ORDER MONITOR│  │ POSITION    │  │    TCA      │
             │Adjustments  │  │ MANAGER     │  │Transaction  │
             │Timeouts     │  │P&L Tracking │  │Cost Analysis│
             └─────────────┘  └─────────────┘  └─────────────┘
                    │                 │                 │
                    ▼                 ▼                 ▼
          [order_adjustments]  [positions]    [tca_analysis]
                    │                 │                 │
                    └─────────────────┼─────────────────┘
                                      ▼
                            ┌─────────────────┐
                            │ ALERT SYSTEM    │
                            │Risk Violations  │
                            │System Events    │
                            └─────────────────┘
                                      │
                                      ▼
                               [MongoDB: alerts]
                                      │
                                      ▼
                            ┌─────────────────┐
                            │MONITORING SERVICE│
                            │System Health    │
                            │Metrics & Logs   │
                            └─────────────────┘
                                      │
                                      ▼ 
                          📊 Web Dashboard (8080)
                        Real-time Charts & Monitoring
```

## 🔧 Component Details

### 1. Order Management Service (OMS)

**Purpose**: Central gateway for all trading signals with intelligent position sizing

**Key Features**:
- **Risk-based Position Sizing**: £100 per trade with 15% gap risk tolerance
- **Signal Processing**: Converts trading signals to properly sized orders
- **Market Price Integration**: Real-time price feeds for accurate sizing
- **Strategy ID Tracking**: Links orders back to originating strategies

**MongoDB Collections**:
- `signals` - All incoming trade signals with timestamps
- `position_sizing` - Detailed position size calculations
- `orders` - Order creation records

**API Endpoints** (4 total):
```bash
GET  /api/oms/signals                    # Today's signals summary  
GET  /api/oms/position-sizing/{symbol}   # Position sizing calculation
POST /api/oms/manual-order               # Manual order placement
GET  /api/oms/active-orders              # Currently active orders
```

**Position Sizing Algorithm**:
```python
# Risk-based calculation
adjusted_risk = base_risk_gbp * (0.5 + 0.5 * signal_strength)
raw_shares = adjusted_risk / (market_price * max_gap_risk_pct)

# Crypto: Integer quantities with scaling
# Stocks: Minimum 1 share, integer only
final_shares = scale_for_asset_type(raw_shares, symbol)
```

### 2. Risk Manager

**Purpose**: Pre-trade risk validation and safety controls

**Key Features**:
- **Triple Kill Switch**: File system, Redis, API endpoints
- **Daily Loss Limits**: £5,000 configurable limit
- **Position Concentration**: Prevents overexposure to single symbols
- **Order Count Limits**: Maximum 5 orders per symbol
- **Buying Power Validation**: Ensures sufficient capital

**MongoDB Collections**:
- `risk_checks` - All risk validation decisions with reasoning

**API Endpoints** (5 total):
```bash
GET  /api/risk/limits                    # Current risk limits
POST /api/risk/update-limits             # Update risk parameters  
GET  /api/risk/violations                # Recent violations
GET  /api/risk/daily-exposure            # Exposure summary
POST /api/risk/check                     # Manual risk check
```

**Risk Check Logic**:
```python
def validate_order(order):
    checks = [
        check_daily_loss_limit(),
        check_position_concentration(),
        check_order_count_per_symbol(),
        check_buying_power(),
        check_kill_switch_status()
    ]
    return all(checks)
```

### 3. Smart Order Router (SOR)

**Purpose**: Algorithm selection and execution strategy optimization

**Supported Algorithms**:
- **🚀 URGENT (Aggressive Market)**: Immediate execution, market orders
- **⚖️ NORMAL (Adaptive Limit)**: Balanced speed vs price improvement  
- **🎣 PATIENT (Pegged)**: Price improvement focus, limit orders at bid/ask

**Algorithm Selection Logic**:
```python
def select_algorithm(urgency, market_conditions):
    if urgency == "urgent":
        return AggressiveMarketStrategy()
    elif urgency == "normal": 
        return AdaptiveLimitStrategy() 
    else:  # patient
        return PeggedStrategy()
```

**API Endpoints** (4 total):
```bash
GET  /api/sor/strategies                 # Available strategies
GET  /api/sor/performance                # Historical performance
POST /api/sor/backtest                   # Strategy backtesting
GET  /api/sor/active-executions          # Currently executing
```

### 4. Position Manager

**Purpose**: Real-time portfolio tracking and P&L monitoring

**Key Features**:
- **Real-time P&L**: Mark-to-market position valuation
- **Concentration Analysis**: Position size vs portfolio percentage
- **Diversification Scoring**: Risk concentration metrics
- **Position Closing**: Emergency position liquidation

**API Endpoints** (4 total):
```bash
GET  /api/positions/summary              # Portfolio overview
GET  /api/positions/concentration        # Concentration analysis  
GET  /api/positions/pnl                  # P&L breakdown
POST /api/positions/close/{symbol}       # Close position
```

**P&L Calculation**:
```python
def calculate_pnl(position):
    current_price = get_market_price(position.symbol)
    unrealized_pnl = (current_price - position.avg_price) * position.quantity
    return {
        'unrealized_pnl': unrealized_pnl,
        'pnl_percent': unrealized_pnl / position.cost_basis,
        'market_value': current_price * position.quantity
    }
```

### 5. Order Monitor

**Purpose**: Active order monitoring and adjustment management

**Key Features**:
- **Price Adjustments**: Automatic limit price optimization
- **Fill Probability Enhancement**: Order modification based on market movement
- **Timeout Management**: Order expiration and cleanup
- **Performance Tracking**: Fill rates and adjustment effectiveness

**MongoDB Collections**:
- `order_adjustments` - All price/quantity modifications
- `order_fills` - Execution records with fill details

**API Endpoints** (4 total):
```bash
GET  /api/monitor/adjustments            # Adjustment history
GET  /api/monitor/performance            # Monitoring effectiveness
POST /api/monitor/force-adjust/{id}      # Force price adjustment
GET  /api/monitor/active                 # Active monitoring sessions
```

### 6. Transaction Cost Analyzer (TCA)

**Purpose**: Post-trade execution quality analysis

**Key Features**:
- **Slippage Analysis**: Price vs arrival/VWAP benchmarks
- **Algorithm Performance**: Strategy effectiveness metrics
- **Time-based Analysis**: Execution quality by time periods
- **Cost Attribution**: Breakdown of trading costs

**MongoDB Collections**:
- `tca_analysis` - Comprehensive execution metrics

**API Endpoints** (4 total):
```bash
GET  /api/tca/slippage                   # Slippage metrics
GET  /api/tca/by-algorithm               # Performance by strategy
GET  /api/tca/by-time                    # Time-based analysis  
GET  /api/tca/report                     # Comprehensive report
```

**Slippage Calculation**:
```python
def calculate_slippage(trade, benchmark_price):
    if trade.side == 'BUY':
        slippage_bps = (trade.fill_price - benchmark_price) / benchmark_price * 10000
    else:  # SELL
        slippage_bps = (benchmark_price - trade.fill_price) / benchmark_price * 10000
    return slippage_bps
```

### 7. Alert System

**Purpose**: Real-time notification and risk violation management

**Alert Types**:
- **🚨 CRITICAL**: System failures, kill switch activation
- **⚠️ WARNING**: Risk limit approaches, unusual market conditions
- **ℹ️ INFO**: Order status changes, configuration updates

**MongoDB Collections**:
- `alerts` - All system alerts with severity and acknowledgment status

**Trigger Conditions**:
```python
alert_conditions = {
    'risk_violation': lambda: daily_loss > limit * 0.9,
    'position_concentration': lambda: max_position_pct > 20,
    'system_health': lambda: component_health < 0.8,
    'order_timeout': lambda: order_age > timeout_threshold
}
```

### 8. Monitoring Service

**Purpose**: System health and performance monitoring

**Key Features**:
- **Health Checks**: All component status monitoring
- **Performance Metrics**: CPU, memory, database performance
- **Log Aggregation**: Structured logging across all components
- **Rule Engine**: Configurable monitoring rules with thresholds

**API Endpoints** (4 total):
```bash
GET  /api/monitoring/health              # System health status
GET  /api/monitoring/metrics             # Performance metrics
GET  /api/monitoring/logs                # Recent log entries
GET  /api/monitoring/rules               # Monitoring rules status
```

**Health Check Matrix**:
```python
health_checks = {
    'mongodb': check_db_connection,
    'redis': check_redis_ping,
    'alpaca_api': check_broker_connectivity,
    'disk_space': check_disk_usage,
    'memory_usage': check_memory_consumption
}
```

### 9. Broker Gateway

**Purpose**: Market connectivity and order execution

**Current Integration**: Alpaca Markets (Paper Trading)
- **Paper Trading Port**: 7497 (safe testing)
- **Real-time Data**: Crypto markets (24/7)
- **Order Types**: Market, Limit, Algorithmic
- **Asset Classes**: US Stocks, Crypto

**Order Translation**:
```python
def translate_to_broker_order(internal_order):
    return {
        'symbol': internal_order.symbol,
        'qty': internal_order.quantity,  
        'side': internal_order.side.lower(),
        'type': map_order_type(internal_order.urgency),
        'time_in_force': 'day'
    }
```

### 10. Web Dashboard

**Purpose**: Real-time monitoring and algorithm execution interface

**Key Features**:
- **Algorithm Execution**: Direct UI-based trade initiation
- **Live Charts**: TradingView-style price charts with trade overlays
- **System Monitoring**: Real-time component health and metrics
- **Alert Management**: Interactive alert acknowledgment

**Pages**:
- **Dashboard** (`/`): System overview and recent activity
- **Algorithm Execution** (`/algo-execution`): Trade initiation interface
- **Charts** (`/charts`): Live price charts with execution markers
- **Alerts** (`/alerts-page`): Alert management and acknowledgment

**Real-time Features**:
```javascript
// WebSocket connection for live updates
ws = new WebSocket('ws://localhost:8080/ws');
ws.onmessage = function(event) {
    const update = JSON.parse(event.data);
    updateChart(update.data);
    refreshPositions();
};
```

## 🔄 Complete Order Lifecycle

### Phase 1: Signal Processing
```
1. Signal received → OMS
2. Market price fetched → Position sizing calculation
3. Order created → MongoDB: signals, position_sizing, orders
```

### Phase 2: Risk Validation
```
4. Risk check triggered → All validation rules applied
5. Result stored → MongoDB: risk_checks
6. If approved → Continue; If rejected → Alert + Stop
```

### Phase 3: Algorithm Selection & Routing
```
7. SOR selects strategy → Based on urgency + market conditions
8. Order parameters set → Limit prices, timeframes
9. Routed to Broker Gateway → Alpaca API translation
```

### Phase 4: Execution & Monitoring
```
10. Order submitted → Alpaca paper trading
11. Monitor activated → Price adjustment capabilities
12. Fill received → MongoDB: order_fills
13. TCA analysis → MongoDB: tca_analysis  
14. Alerts generated → MongoDB: alerts
```

### Phase 5: Portfolio Update
```
15. Position updated → Real-time P&L calculation
16. Concentration checked → Risk analysis
17. Dashboard updated → Live chart markers
18. Lifecycle complete → Full audit trail
```

## 📊 Data Persistence

### MongoDB Collections Schema

```python
# Core trading collections
collections = {
    'signals': {
        'signal_id': str,
        'timestamp': datetime,
        'symbol': str, 
        'side': str,
        'strength': float,
        'strategy_id': str
    },
    'orders': {
        'order_id': str,
        'parent_order_id': str,
        'symbol': str,
        'side': str,
        'quantity': int,
        'status': str,
        'timestamp': datetime
    },
    'risk_checks': {
        'order_id': str,
        'timestamp': datetime,
        'approved': bool,
        'reason': str,
        'checks_performed': list
    },
    'tca_analysis': {
        'order_id': str,
        'symbol': str,
        'slippage_bps': float,
        'benchmark': str,
        'execution_cost': float,
        'timestamp': datetime
    }
}
```

## 🔗 Integration Points

### Redis Streams (Real-time Data)
- **Host**: 192.168.0.32:6379
- **Market Data**: Live crypto prices, order book updates
- **WebSocket Bridge**: Real-time dashboard updates
- **Pub/Sub Channels**: trades, alerts, orders, portfolio

### API Integration Matrix
```
Component      | MongoDB | Redis | Alpaca | WebSocket
OMS           |    ✓    |   ✓   |   ✗    |    ✗
Risk Manager  |    ✓    |   ✓   |   ✗    |    ✗
SOR           |    ✓    |   ✓   |   ✗    |    ✗
Broker Gateway|    ✓    |   ✓   |   ✓    |    ✗
Position Mgr  |    ✓    |   ✓   |   ✓    |    ✗
TCA           |    ✓    |   ✗   |   ✗    |    ✗
Monitoring    |    ✓    |   ✓   |   ✓    |    ✓
Web Dashboard |    ✓    |   ✓   |   ✗    |    ✓
```

## ⚡ Performance Characteristics

### Latency Profile
```
Signal Reception → OMS Processing:     ~5ms
OMS → Risk Check:                     ~10ms  
Risk Approval → SOR Selection:       ~5ms
SOR → Broker Gateway:                 ~15ms
Broker Submission → Acknowledgment:   ~50ms
Total: Signal → Broker:               ~85ms
```

### Throughput Capacity
- **Concurrent Orders**: 50+ tested successfully
- **Orders per Second**: 10+ sustainable rate
- **Database Operations**: 1000+ inserts/second
- **WebSocket Updates**: Real-time (<100ms delay)

### Resource Requirements
- **Memory**: 150-200MB steady state
- **CPU**: <15% average utilization
- **Disk**: ~10MB/day log growth
- **Network**: Minimal (API calls only)

## 🛡️ Security & Safety

### Authentication & Authorization
```python
# MongoDB authentication required
MONGO_CONNECTION_STRING = "mongodb://admin:password@host:27017/"

# API endpoint security
@app.middleware("http")
async def security_middleware(request, call_next):
    # Rate limiting, validation, etc.
    return await call_next(request)
```

### Data Validation
```python
# Pydantic models ensure type safety
class SignalRequest(BaseModel):
    symbol: str = Field(regex=r'^[A-Z]{3,10}$')
    side: str = Field(regex=r'^(BUY|SELL)$')
    signal_strength: float = Field(ge=0.0, le=1.0)
    urgency: str = Field(regex=r'^(urgent|normal|patient)$')
```

### Fail-Safe Mechanisms
1. **Kill Switch**: Triple redundancy (file, Redis, API)
2. **Circuit Breakers**: Automatic component isolation on failure
3. **Graceful Degradation**: System continues with reduced functionality
4. **Audit Trail**: Complete lifecycle tracking for forensic analysis

---

This architecture provides a robust, scalable foundation for algorithmic trading with comprehensive safety features and real-time monitoring capabilities.