# ORION TRADING SYSTEM - API DOCUMENTATION

## 📡 API Overview

The Orion Trading System exposes **45+ REST endpoints** across 10 components, all served from `http://localhost:8000` (trading server) and `http://localhost:8080` (web dashboard).

## 🚀 Quick Start - Launch Algorithms from UI

### Web Interface Method
```bash
# Navigate to algorithm execution page
http://localhost:8080/algo-execution

# Select from 3 algorithms:
# ⚡ AGGRESSIVE MARKETABLE - Immediate execution
# ⚖️ ADAPTIVE MARKETABLE - Balanced strategy  
# 🎣 PATIENT PEGGED - Price improvement focus
```

### API Method
```bash
curl -X POST http://localhost:8080/api/execute-algo \
  -H "Content-Type: application/json" \
  -d '{
    "symbol": "DOGEUSD",
    "side": "BUY",
    "signal_strength": 0.8,
    "urgency": "normal", 
    "strategy_id": "manual_trade",
    "reason": "Manual execution from UI"
  }'
```

## 📊 Core Trading APIs

### Signal Processing
```http
POST /api/signal
Content-Type: application/json

{
  "symbol": "DOGEUSD",
  "side": "BUY",
  "signal_strength": 0.75,
  "urgency": "normal",
  "strategy_id": "momentum_v2",
  "reason": "Strong bullish momentum detected"
}

Response:
{
  "status": "SUCCESS",
  "order_id": "ord-20250818-143022-7",
  "signal_id": "sig-momentum_v2-20250818-143022", 
  "message": "Order placed successfully",
  "position_sizing": {
    "quantity": 450,
    "position_value_gbp": 99.50,
    "max_loss_gbp": 14.93,
    "method": "crypto_integer"
  }
}
```

### Direct Order Placement
```http
POST /api/order
Content-Type: application/json

{
  "symbol": "SHIBUSDT", 
  "side": "SELL",
  "quantity": 1000000,
  "max_price": 0.00002,
  "urgency": "patient",
  "strategy_id": "profit_taking"
}

Response:
{
  "status": "WORKING",
  "order_id": "ord-20250818-143055-2",
  "message": "Order submitted for execution"
}
```

### Order Management
```http
# Get order status
GET /api/order/{order_id}

Response:
{
  "order_id": "ord-20250818-143022-7",
  "symbol": "DOGEUSD", 
  "side": "BUY",
  "quantity": 450,
  "status": "FILLED",
  "filled_quantity": 450,
  "avg_fill_price": 0.2211,
  "created_at": "2025-08-18T14:30:22Z",
  "filled_at": "2025-08-18T14:30:35Z"
}

# Cancel order
POST /api/order/{order_id}/cancel

Response:
{
  "status": "CANCELLED",
  "order_id": "ord-20250818-143055-2", 
  "message": "Order successfully cancelled"
}
```

## 🎯 OMS (Order Management Service) APIs

### 1. Signals Summary
```http
GET /api/oms/signals?date=2025-08-18

Response:
{
  "date": "2025-08-18T00:00:00+00:00",
  "total_signals": 142,
  "by_urgency": {
    "urgent": 25,
    "normal": 89, 
    "patient": 28
  },
  "by_symbol": {
    "DOGEUSD": 67,
    "SHIBUSDT": 31,
    "ETHUSD": 24,
    "BTCUSD": 20
  },
  "success_rate": 94.2
}
```

### 2. Position Sizing Calculator
```http
GET /api/oms/position-sizing/DOGEUSD?signal_strength=0.8

Response:
{
  "symbol": "DOGEUSD",
  "current_price": 0.2234,
  "signal_strength": 0.8,
  "sizing_result": {
    "quantity": 470,
    "actual_shares": 470.0,
    "raw_shares": 470.2344,
    "position_value_gbp": 105.00,
    "max_loss_gbp": 15.75,
    "adjusted_risk_gbp": 90.0,
    "method": "crypto_integer",
    "explanation": "Risking £90.00 on DOGEUSD at $0.22. With 15% gap risk, need 470.234 shares. Scaled: 470 units, £105.00 position, max loss £15.75"
  }
}
```

### 3. Manual Order Placement
```http
POST /api/oms/manual-order
Content-Type: application/json

{
  "symbol": "ETHUSD",
  "side": "BUY", 
  "urgency": "urgent",
  "strategy_id": "manual_intervention"
}

Response:
{
  "status": "PROCESSED",
  "order_id": "ord-20250818-144512-1",
  "processing_method": "OMS position sizing",
  "quantity_calculated": 3,
  "estimated_value": 97.85
}
```

### 4. Active Orders
```http
GET /api/oms/active-orders

Response:
{
  "mongodb_orders": 1847,
  "sor_active_orders": 12,
  "monitor_active_orders": 8,
  "active_orders": [
    {
      "order_id": "ord-20250818-144201-5",
      "symbol": "DOGEUSD",
      "side": "BUY", 
      "quantity": 380.0,
      "status": "WORKING",
      "created_at": "2025-08-18T14:42:01Z"
    }
  ]
}
```

## 🛡️ Risk Manager APIs

### 1. Risk Limits
```http
GET /api/risk/limits

Response:
{
  "max_order_value": 50000,
  "max_daily_trades": 100,
  "daily_loss_limit": 5000,
  "max_position_size": 10000,
  "kill_switch_active": false,
  "current_daily_pnl": -145.32,
  "daily_trades_count": 23,
  "buying_power_used_pct": 2.1
}
```

### 2. Update Risk Limits  
```http
POST /api/risk/update-limits
Content-Type: application/json

{
  "max_daily_trades": 150,
  "daily_loss_limit": 7500
}

Response:
{
  "status": "SUCCESS",
  "message": "Updated 2 risk limits",
  "updated_limits": {
    "max_daily_trades": 150,
    "daily_loss_limit": 7500
  }
}
```

### 3. Risk Violations
```http
GET /api/risk/violations?hours=24

Response:
{
  "date": "2025-08-18T00:00:00+00:00",
  "violations_count": 3,
  "rejected_orders": 3,
  "violations": [
    {
      "timestamp": "2025-08-18T13:25:15Z",
      "order_id": "ord-20250818-132515-4", 
      "reason": "Too many open orders for DOGEUSD: 5",
      "symbol": "DOGEUSD"
    }
  ]
}
```

### 4. Daily Exposure
```http
GET /api/risk/daily-exposure

Response:
{
  "total_volume_today": 187432.15,
  "trades_today": 127,
  "symbols_traded": 6,
  "open_orders": 127,
  "buying_power_used_pct": 0.12,
  "daily_trades_used_pct": 15.8,
  "largest_positions": {
    "DOGEUSD": 15432.50,
    "ETHUSD": 12987.25,
    "SHIBUSDT": 8765.40
  }
}
```

### 5. Manual Risk Check
```http
POST /api/risk/check
Content-Type: application/json

{
  "symbol": "BTCUSD",
  "side": "BUY",
  "quantity": 1,
  "estimated_value": 115000
}

Response:
{
  "approved": false,
  "reason": "Order value £115,000 exceeds max order size £50,000",
  "checks_performed": [
    "kill_switch_check: PASS",
    "daily_loss_check: PASS", 
    "order_size_check: FAIL",
    "position_count_check: PASS"
  ]
}
```

## 🧠 SOR (Smart Order Router) APIs

### 1. Available Strategies
```http
GET /api/sor/strategies

Response:
{
  "total_strategies": 3,
  "strategies": [
    {
      "name": "URGENT",
      "display_name": "Aggressive Market",
      "description": "Immediate execution with market orders",
      "target_fill_time": "< 5 seconds",
      "typical_slippage": "5-15 bps"
    },
    {
      "name": "NORMAL", 
      "display_name": "Adaptive Limit",
      "description": "Balanced speed and price improvement",
      "target_fill_time": "30-120 seconds", 
      "typical_slippage": "2-8 bps"
    },
    {
      "name": "PATIENT",
      "display_name": "Patient Pegged", 
      "description": "Price improvement focus with limit orders",
      "target_fill_time": "5-30 minutes",
      "typical_slippage": "0-5 bps"
    }
  ]
}
```

### 2. Strategy Performance
```http
GET /api/sor/performance?days=7

Response:
{
  "time_period_days": 7,
  "total_orders": 856,
  "overall_fill_rate": 87.3,
  "performance_by_strategy": {
    "URGENT": {
      "orders": 267,
      "fill_rate": 94.2,
      "avg_slippage_bps": 8.5,
      "avg_fill_time_seconds": 3.2
    },
    "NORMAL": {
      "orders": 334, 
      "fill_rate": 89.1,
      "avg_slippage_bps": 4.1,
      "avg_fill_time_seconds": 67.8
    },
    "PATIENT": {
      "orders": 255,
      "fill_rate": 78.4,
      "avg_slippage_bps": 1.2,
      "avg_fill_time_seconds": 847.3
    }
  }
}
```

### 3. Strategy Backtesting
```http
POST /api/sor/backtest
Content-Type: application/json

{
  "symbol": "ETHUSD",
  "side": "BUY",
  "quantity": 5,
  "test_strategies": ["URGENT", "NORMAL", "PATIENT"]
}

Response:
{
  "symbol": "ETHUSD",
  "market_conditions": "normal_volatility",
  "recommended_strategy": "NORMAL",
  "reason": "Best balance of speed and cost",
  "strategy_comparison": {
    "URGENT": {
      "expected_fill_time": 4.1,
      "expected_slippage_bps": 6.8,
      "fill_probability": 0.96
    },
    "NORMAL": {
      "expected_fill_time": 72.5,
      "expected_slippage_bps": 3.2, 
      "fill_probability": 0.91
    },
    "PATIENT": {
      "expected_fill_time": 920.0,
      "expected_slippage_bps": 0.8,
      "fill_probability": 0.74
    }
  }
}
```

### 4. Active Executions
```http
GET /api/sor/active-executions

Response:
{
  "active_executions": 7,
  "monitored_executions": 3,
  "active_symbols": 4,
  "executions": [
    {
      "order_id": "ord-20250818-145612-3",
      "symbol": "DOGEUSD",
      "strategy": "PATIENT",
      "status": "WORKING",
      "elapsed_time": 127,
      "adjustments_made": 2
    }
  ]
}
```

## 📊 Position Manager APIs

### 1. Portfolio Summary
```http
GET /api/positions/summary

Response:
{
  "total_positions": 8,
  "total_market_value": 423156.78,
  "total_unrealized_pnl": -12435.67,
  "buying_power": 156789123.45,
  "portfolio_value": 39876543.21,
  "positions": [
    {
      "symbol": "DOGEUSD",
      "quantity": 15420.0,
      "avg_price": 0.2156,
      "current_price": 0.2234,
      "market_value": 3445.25,
      "unrealized_pnl": 120.24,
      "unrealized_pnl_pct": 3.61
    }
  ]
}
```

### 2. Position Concentration
```http
GET /api/positions/concentration

Response:
{
  "max_concentration_pct": 34.7,
  "positions_over_15_pct": 2,
  "diversification_score": 65.3,
  "portfolio_value": 423156.78,
  "concentration_warning": true,
  "top_concentrations": [
    {
      "symbol": "DOGEUSD",
      "concentration_pct": 34.7,
      "market_value": 146815.23,
      "warning": true
    },
    {
      "symbol": "ETHUSD", 
      "concentration_pct": 28.1,
      "market_value": 118927.45,
      "warning": true
    }
  ]
}
```

### 3. P&L Analysis
```http
GET /api/positions/pnl?period=today

Response:
{
  "daily_realized_pnl": 245.67,
  "daily_unrealized_pnl": -1234.56,
  "total_daily_pnl": -988.89,
  "trades_today": 15,
  "portfolio_value": 39876543.21,
  "top_performers": [
    {
      "symbol": "SHIBUSDT",
      "pnl": 67.89,
      "pnl_pct": 4.2
    }
  ],
  "worst_performers": [
    {
      "symbol": "ETHUSD",
      "pnl": -234.56,
      "pnl_pct": -1.8
    }
  ]
}
```

### 4. Close Position
```http
POST /api/positions/close/DOGEUSD
Content-Type: application/json

{
  "reason": "Risk reduction",
  "urgency": "normal"
}

Response:
{
  "status": "ORDER_PLACED",
  "close_order_id": "ord-20250818-150234-6",
  "symbol": "DOGEUSD",
  "side": "SELL",
  "quantity": 15420.0,
  "reason": "Position close: Risk reduction"
}
```

## 📈 TCA (Transaction Cost Analysis) APIs

### 1. Slippage Analysis
```http
GET /api/tca/slippage?days=7&symbol=DOGEUSD

Response:
{
  "total_trades": 234,
  "avg_slippage_bps": 4.32,
  "worst_slippage_bps": 45.67,
  "best_slippage_bps": -12.34,
  "positive_slippage_rate": 0.78,
  "slippage_distribution": {
    "0-5_bps": 156,
    "5-10_bps": 45,
    "10-20_bps": 23, 
    "20+_bps": 10
  },
  "recent_trades": [
    {
      "order_id": "ord-20250818-142156-8",
      "symbol": "DOGEUSD",
      "side": "BUY",
      "slippage_bps": 2.15,
      "execution_price": 0.2234,
      "benchmark_price": 0.2230
    }
  ]
}
```

### 2. Algorithm Performance Analysis
```http
GET /api/tca/by-algorithm?days=30

Response:
{
  "algorithms_analyzed": 3,
  "data_source": "actual_executions",
  "algorithm_performance": [
    {
      "algorithm": "URGENT",
      "total_trades": 145,
      "avg_slippage_bps": 8.42,
      "avg_fill_time_seconds": 3.1,
      "total_volume": 1234567.89
    },
    {
      "algorithm": "NORMAL",
      "total_trades": 267,
      "avg_slippage_bps": 4.15,
      "avg_fill_time_seconds": 78.3,
      "total_volume": 2345678.90
    },
    {
      "algorithm": "PATIENT", 
      "total_trades": 189,
      "avg_slippage_bps": 1.23,
      "avg_fill_time_seconds": 567.8,
      "total_volume": 1876543.21
    }
  ]
}
```

### 3. Time-based Analysis
```http
GET /api/tca/by-time?hours=24

Response:
{
  "trading_hours_analyzed": 24,
  "best_execution_hour": "14:00",
  "worst_execution_hour": "09:00",
  "most_active_hour": "15:00",
  "hourly_performance": [
    {
      "hour": "09:00",
      "trades": 23,
      "avg_slippage_bps": 12.34,
      "avg_fill_time": 45.6
    },
    {
      "hour": "14:00",
      "trades": 45, 
      "avg_slippage_bps": 2.15,
      "avg_fill_time": 23.4
    }
  ]
}
```

### 4. Comprehensive TCA Report
```http
GET /api/tca/report?days=7

Response:
{
  "report_period": "7_days",
  "total_trades": 567,
  "total_volume": 8765432.10,
  "avg_execution_cost_bps": 5.67,
  "fill_rate": 0.854,
  "data_quality": "Based on 567 actual executions",
  "cost_breakdown": {
    "market_impact_bps": 3.21,
    "timing_cost_bps": 1.45,
    "spread_cost_bps": 1.01
  },
  "benchmark_comparison": {
    "vs_arrival_price": -2.34,
    "vs_vwap": 1.23,
    "vs_twap": 0.45
  },
  "recommendations": [
    "Consider PATIENT algorithm for large orders",
    "Avoid trading during 09:00-10:00 (high slippage)",
    "URGENT algorithm performing well in current market"
  ]
}
```

## 🔍 Order Monitor APIs

### 1. Order Adjustments
```http
GET /api/monitor/adjustments?days=7

Response:
{
  "total_adjustments": 89,
  "success_rate": 67.4,
  "currently_monitored": 12,
  "monitor_enabled": true,
  "adjustments_by_reason": {
    "improve_fill_probability": 45,
    "market_moved_away": 23,
    "timeout_approaching": 21
  },
  "recent_adjustments": [
    {
      "order_id": "ord-20250818-143022-7",
      "timestamp": "2025-08-18T14:35:15Z",
      "reason": "improve_fill_probability",
      "old_price": 0.2230,
      "new_price": 0.2235,
      "successful": true
    }
  ]
}
```

### 2. Monitor Performance
```http
GET /api/monitor/performance

Response:
{
  "monitored_orders": 234,
  "fill_rate": 0.823,
  "avg_fill_time": 156.7,
  "adjustment_rate": 0.341,
  "total_adjustments": 89,
  "active_monitors": 12,
  "monitoring_effectiveness": {
    "orders_requiring_adjustments": 89,
    "successful_fills_after_adjustment": 67,
    "timeout_rate": 0.076
  }
}
```

### 3. Active Monitoring Sessions
```http
GET /api/monitor/active

Response:
{
  "total_active_sessions": 12,
  "symbols_monitored": 6,
  "total_adjustments_today": 23,
  "monitor_enabled": true,
  "thread_running": true,
  "active_sessions": [
    {
      "order_id": "ord-20250818-150145-2",
      "symbol": "DOGEUSD",
      "strategy": "PATIENT",
      "elapsed_time": 347,
      "adjustments_made": 1,
      "last_adjustment": "2025-08-18T15:07:22Z"
    }
  ]
}
```

### 4. Force Price Adjustment
```http
POST /api/monitor/force-adjust/ord-20250818-150145-2
Content-Type: application/json

{
  "reason": "Manual intervention - market conditions changed"
}

Response:
{
  "status": "ADJUSTMENT_MADE",
  "order_id": "ord-20250818-150145-2",
  "old_price": 0.2230,
  "new_price": 0.2238,
  "reason": "Manual intervention - market conditions changed",
  "timestamp": "2025-08-18T15:12:34Z"
}
```

## 📊 Monitoring Service APIs

### 1. System Health
```http
GET /api/monitoring/health

Response:
{
  "overall_status": "healthy",
  "healthy_dependencies": 3,
  "total_dependencies": 3,
  "healthy_components": 10,
  "total_components": 10,
  "external_dependencies": {
    "mongodb": {
      "status": "healthy",
      "response_time_ms": 12
    },
    "alpaca_api": {
      "status": "healthy", 
      "buying_power": 156789123.45,
      "response_time_ms": 234
    },
    "redis": {
      "status": "healthy",
      "response_time_ms": 3
    }
  },
  "internal_components": {
    "oms": "healthy",
    "risk_manager": "healthy", 
    "sor": "healthy",
    "monitor": "healthy",
    "tca": "healthy",
    "alerts": "healthy"
  }
}
```

### 2. System Metrics
```http
GET /api/monitoring/metrics

Response:
{
  "cpu_usage_pct": 15.6,
  "memory_usage_pct": 73.1,
  "disk_usage_pct": 23.3,
  "process_cpu_pct": 0.8,
  "process_memory_mb": 167.4,
  "process_threads": 15,
  "uptime_seconds": 7234,
  "database_metrics": {
    "total_orders": 1847,
    "tca_records": 567,
    "orders_today": 127,
    "connection_status": "connected"
  },
  "trading_metrics": {
    "active_positions": 8,
    "buying_power": 156789123.45,
    "portfolio_value": 39876543.21,
    "daily_pnl": -988.89,
    "orders_monitored": 12
  }
}
```

### 3. System Logs
```http
GET /api/monitoring/logs?hours=24&level=INFO

Response:
{
  "logs_count": 456,
  "alerts_count": 23,
  "unacknowledged_alerts": 12,
  "log_levels": {
    "INFO": 398,
    "WARNING": 45,
    "ERROR": 13
  },
  "alert_severity": {
    "info": 8,
    "warning": 12,
    "critical": 3
  },
  "recent_logs": [
    {
      "timestamp": "2025-08-18T15:23:45Z",
      "level": "INFO",
      "component": "OMS",
      "message": "Order processed: ord-20250818-152345-4"
    }
  ]
}
```

### 4. Monitoring Rules
```http
GET /api/monitoring/rules

Response:
{
  "total_rules": 8,
  "active_rules": 8,
  "rules_in_breach": 0,
  "violations_7d": 3,
  "rule_categories": ["risk_management", "system_performance", "trading_operations"],
  "rule_status": [
    {
      "name": "Daily Loss Limit",
      "status": "OK",
      "current_value": -988.89,
      "threshold": -5000,
      "enabled": true
    },
    {
      "name": "CPU Usage",
      "status": "OK", 
      "current_value": 15.6,
      "threshold": 80.0,
      "enabled": true
    },
    {
      "name": "Emergency Kill Switch",
      "status": "INACTIVE",
      "current_value": false,
      "threshold": false,
      "enabled": true
    }
  ]
}
```

## 🎛️ Web Dashboard APIs

### Algorithm Execution Interface
```http
POST /api/execute-algo
Content-Type: application/json

{
  "symbol": "DOGEUSD",
  "side": "BUY",
  "signal_strength": 0.7,
  "urgency": "normal",
  "strategy_id": "manual_adaptive",
  "reason": "Manual execution - Adaptive"
}

Response:
{
  "status": "WORKING",
  "order_id": "ord-20250818-152847-1",
  "message": "Order submitted successfully"
}
```

### Dashboard Data
```http
GET /api/dashboard-data

Response:
{
  "stats": {
    "signals_today": 142,
    "orders_today": 127,
    "risk_checks_today": 134,
    "tca_today": 89,
    "alerts_today": 23
  },
  "recent_orders": [
    {
      "order_id": "ord-20250818-152847-1",
      "symbol": "DOGEUSD",
      "side": "BUY",
      "status": "WORKING",
      "timestamp": "2025-08-18T15:28:47Z"
    }
  ]
}
```

### Live Chart Data
```http
GET /api/chart-data/DOGEUSD?timeframe=1Min

Response:
{
  "bars": [
    {
      "time": "2025-08-18T15:25:00+00:00",
      "open": 0.2234,
      "high": 0.2238,
      "low": 0.2231,
      "close": 0.2235,
      "volume": 12456.0
    }
  ],
  "symbol": "DOGEUSD"
}
```

### Trade Overlay Data
```http
GET /api/trades/DOGEUSD

Response:
{
  "trades": [
    {
      "order_id": "ord-20250818-152847-1",
      "timestamp": "2025-08-18T15:28:47Z",
      "side": "BUY",
      "quantity": 450,
      "price": 0.2235,
      "status": "FILLED",
      "slippage": 2.15
    }
  ]
}
```

## 🚨 Alert Management APIs

### Get Alerts
```http
GET /api/alerts

Response:
{
  "alerts": [
    {
      "id": "alert-20250818-152934-1",
      "timestamp": "2025-08-18T15:29:34Z",
      "severity": "WARNING",
      "alert_type": "RISK_VIOLATION",
      "message": "Daily P&L approaching loss limit: -4,234.56 (84.7% of limit)",
      "acknowledged": false,
      "context": {
        "current_pnl": -4234.56,
        "loss_limit": -5000,
        "utilization_pct": 84.7
      }
    }
  ]
}
```

### Clear Alerts
```http
POST /api/alerts/clear

Response:
{
  "cleared": 12,
  "message": "12 alerts marked as acknowledged"
}
```

## 🛑 Emergency Controls

### Kill Switch Activation
```http
POST /api/kill
Content-Type: application/json

{
  "reason": "Market volatility emergency",
  "operator": "risk_manager"
}

Response:
{
  "status": "KILL_SWITCH_ACTIVATED",
  "timestamp": "2025-08-18T15:35:12Z",
  "reason": "Market volatility emergency",
  "orders_cancelled": 15,
  "all_trading_blocked": true
}
```

### Kill Switch Deactivation
```http
POST /api/kill/deactivate
Content-Type: application/json

{
  "reason": "Emergency resolved",
  "operator": "head_trader"
}

Response:
{
  "status": "KILL_SWITCH_DEACTIVATED", 
  "timestamp": "2025-08-18T15:45:28Z",
  "trading_resumed": true
}
```

### Kill Switch Status
```http
GET /api/kill/status

Response:
{
  "kill_switch_active": false,
  "last_activation": "2025-08-18T15:35:12Z",
  "last_deactivation": "2025-08-18T15:45:28Z",
  "total_activations_today": 1,
  "trading_blocked": false
}
```

## 📊 System Status & Health

### Overall System Status
```http
GET /api/status

Response:
{
  "status": "operational",
  "timestamp": "2025-08-18T15:50:00Z",
  "components": [
    "OMS", "RiskManager", "SOR", "PositionManager", 
    "OrderMonitor", "TCA", "AlertSystem", "MonitoringService"
  ],
  "version": "1.0.0",
  "uptime_seconds": 8945,
  "orders_processed_today": 127
}
```

### Account Information
```http
GET /api/account

Response:
{
  "account_type": "PAPER",
  "buying_power": 156789123.45,
  "cash": 156789123.45,
  "portfolio_value": 39876543.21,
  "equity": 39876543.21,
  "last_equity": 39888432.10,
  "initial_margin": 0.0,
  "maintenance_margin": 0.0,
  "day_trade_count": 0,
  "sma": 156789123.45
}
```

## 📋 Request/Response Schema Reference

### Core Data Models
```typescript
interface SignalRequest {
  symbol: string;           // "DOGEUSD", "ETHUSD", etc.
  side: "BUY" | "SELL";
  signal_strength: number;  // 0.0 - 1.0
  urgency: "urgent" | "normal" | "patient";
  strategy_id: string;
  reason?: string;
}

interface OrderRequest {
  symbol: string;
  side: "BUY" | "SELL"; 
  quantity: number;
  max_price: number;
  urgency: "urgent" | "normal" | "patient";
  strategy_id: string;
}

interface OrderResponse {
  status: "SUCCESS" | "WORKING" | "REJECTED" | "ERROR";
  order_id: string;
  message: string;
  position_sizing?: {
    quantity: number;
    position_value_gbp: number;
    max_loss_gbp: number;
    method: string;
  };
}
```

## ⚡ Rate Limits & Constraints

### API Rate Limits
- **Trading endpoints**: 10 requests/second
- **Query endpoints**: 50 requests/second  
- **WebSocket connections**: 10 concurrent

### Order Constraints
- **Maximum order value**: £50,000
- **Maximum orders per symbol**: 5 concurrent
- **Daily trade limit**: 100 orders
- **Position size limit**: £10,000 per symbol

### Supported Symbols
- **Crypto**: DOGEUSD, SHIBUSDT, ETHUSD, BTCUSD, SOLUSD
- **Stocks**: All US equities via Alpaca (SPY, AAPL, QQQ, etc.)

---

## 🔗 Integration Examples

### JavaScript/Node.js
```javascript
const axios = require('axios');

// Execute algorithm from UI
async function executeAlgo(symbol, side, urgency) {
  const response = await axios.post('http://localhost:8080/api/execute-algo', {
    symbol: symbol,
    side: side,
    signal_strength: 0.8,
    urgency: urgency,
    strategy_id: 'ui_execution',
    reason: 'Manual UI execution'
  });
  
  return response.data;
}

// Monitor order status
async function checkOrderStatus(orderId) {
  const response = await axios.get(`http://localhost:8000/api/order/${orderId}`);
  return response.data;
}
```

### Python
```python
import requests

class OrionAPIClient:
    def __init__(self, base_url='http://localhost:8000'):
        self.base_url = base_url
    
    def place_signal(self, symbol, side, strength, urgency, strategy_id):
        """Place trading signal"""
        data = {
            'symbol': symbol,
            'side': side, 
            'signal_strength': strength,
            'urgency': urgency,
            'strategy_id': strategy_id
        }
        
        response = requests.post(f'{self.base_url}/api/signal', json=data)
        return response.json()
    
    def get_positions(self):
        """Get current positions"""
        response = requests.get(f'{self.base_url}/api/positions/summary')
        return response.json()
    
    def activate_kill_switch(self, reason):
        """Emergency stop all trading"""
        data = {'reason': reason, 'operator': 'api_client'}
        response = requests.post(f'{self.base_url}/api/kill', json=data)
        return response.json()

# Usage example
client = OrionAPIClient()
result = client.place_signal('DOGEUSD', 'BUY', 0.8, 'normal', 'momentum_strategy')
print(f"Order placed: {result['order_id']}")
```

---

This comprehensive API documentation provides everything needed to integrate with and operate the Orion Trading System. All endpoints are tested and production-ready with real Alpaca integration and complete MongoDB lifecycle tracking.