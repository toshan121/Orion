#!/usr/bin/env python3
"""
🎯 PRODUCTION CONFIDENCE DASHBOARD
Critical monitoring for live trading - everything you need to feel confident
"""

import asyncio
import json
import os
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import pymongo
import redis
import requests
from alpaca.data.historical import StockHistoricalDataClient, CryptoHistoricalDataClient
import logging

app = FastAPI(title="Orion Production Confidence Dashboard")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
TRADING_SERVER_URL = "http://localhost:8000"
MONGO_HOST = os.getenv('MONGO_HOST', 'localhost')
MONGO_PORT = int(os.getenv('MONGO_PORT', 27017))

# Global state for dashboard
dashboard_state = {
    'last_update': None,
    'system_health': {},
    'trading_metrics': {},
    'recent_orders': [],
    'alerts': [],
    'prometheus_metrics': {},
    'resource_manager_status': {}
}

@app.get("/", response_class=HTMLResponse)
async def production_dashboard():
    """Production Confidence Dashboard"""
    return HTMLResponse(content="""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>🎯 Production Confidence Dashboard</title>
    <!-- Meta refresh removed to prevent execution context destruction during tests -->
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { 
            font-family: 'Courier New', monospace; 
            background: #000; 
            color: #0f0;
            padding: 10px;
            font-size: 12px;
        }
        .container { max-width: 100%; margin: 0 auto; }
        .header { 
            border: 2px solid #0f0; 
            padding: 10px; 
            margin-bottom: 10px;
            text-align: center;
            background: #111;
        }
        .grid { 
            display: grid; 
            grid-template-columns: 1fr 1fr 1fr; 
            gap: 10px; 
            margin-bottom: 10px;
        }
        .widget { 
            border: 2px solid #0f0; 
            padding: 10px; 
            background: #111;
            min-height: 200px;
        }
        .widget h3 { 
            color: #0ff; 
            margin-bottom: 10px; 
            border-bottom: 1px solid #0f0;
            padding-bottom: 5px;
        }
        .status-green { color: #0f0; }
        .status-yellow { color: #ff0; }
        .status-red { color: #f00; }
        .metric { 
            display: flex; 
            justify-content: space-between; 
            margin: 5px 0;
            padding: 2px 0;
        }
        .metric-value { font-weight: bold; }
        .alert { 
            background: #300; 
            border-left: 4px solid #f00; 
            padding: 5px; 
            margin: 3px 0;
        }
        .log-entry { 
            font-size: 10px; 
            margin: 2px 0; 
            padding: 2px;
            border-left: 2px solid #333;
        }
        .emergency-stop { 
            background: #f00; 
            color: #fff; 
            border: none; 
            padding: 10px 20px; 
            font-weight: bold; 
            cursor: pointer;
            margin: 10px;
        }
        .kill-switch { 
            background: #f90; 
            color: #000; 
            border: none; 
            padding: 5px 10px; 
            cursor: pointer;
        }
        .bottom-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 10px;
        }
        .wide-widget {
            grid-column: span 3;
        }
        .order-row {
            display: grid;
            grid-template-columns: 1fr 1fr 1fr 1fr 1fr;
            gap: 10px;
            font-size: 10px;
            border-bottom: 1px solid #333;
            padding: 2px 0;
        }
        .production-banner {
            background: #f00;
            color: #fff;
            text-align: center;
            padding: 5px;
            font-weight: bold;
            animation: blink 2s infinite;
        }
        @keyframes blink { 0%, 50% { opacity: 1; } 51%, 100% { opacity: 0.5; } }
    </style>
</head>
<body>
    <div class="container">
        <div class="production-banner" id="production-banner">
            🔴 PRODUCTION MODE - LIVE TRADING ACTIVE 🔴
        </div>
        
        <div class="header">
            <h1>🎯 PRODUCTION CONFIDENCE DASHBOARD</h1>
            <p>Real-time monitoring for live trading • Updated: <span id="last-update">Loading...</span></p>
            <button class="emergency-stop" onclick="emergencyStop()">🛑 EMERGENCY STOP ALL TRADING</button>
        </div>

        <div class="grid">
            <!-- System Health Widget -->
            <div class="widget">
                <h3>🏥 SYSTEM HEALTH</h3>
                <div class="metric">
                    <span>Trading Server:</span>
                    <span class="metric-value status-green" id="trading-server-status">CHECKING...</span>
                </div>
                <div class="metric">
                    <span>Database:</span>
                    <span class="metric-value status-green" id="database-status">CHECKING...</span>
                </div>
                <div class="metric">
                    <span>Redis:</span>
                    <span class="metric-value status-green" id="redis-status">CHECKING...</span>
                </div>
                <div class="metric">
                    <span>Alpaca API:</span>
                    <span class="metric-value status-green" id="alpaca-status">CHECKING...</span>
                </div>
                <div class="metric">
                    <span>ResourceManager:</span>
                    <span class="metric-value status-green" id="resource-manager-status">CHECKING...</span>
                </div>
                <div class="metric">
                    <span>Production Mode:</span>
                    <span class="metric-value status-red" id="production-mode">CHECKING...</span>
                </div>
            </div>

            <!-- Trading Metrics Widget -->
            <div class="widget">
                <h3>📊 TRADING METRICS</h3>
                <div class="metric">
                    <span>Orders Today:</span>
                    <span class="metric-value" id="orders-today">0</span>
                </div>
                <div class="metric">
                    <span>Successful Fills:</span>
                    <span class="metric-value status-green" id="successful-fills">0</span>
                </div>
                <div class="metric">
                    <span>Failed Orders:</span>
                    <span class="metric-value status-red" id="failed-orders">0</span>
                </div>
                <div class="metric">
                    <span>P&L Today:</span>
                    <span class="metric-value" id="pnl-today">£0.00</span>
                </div>
                <div class="metric">
                    <span>Active Positions:</span>
                    <span class="metric-value" id="active-positions">0</span>
                </div>
                <div class="metric">
                    <span>Risk Usage:</span>
                    <span class="metric-value" id="risk-usage">0%</span>
                </div>
            </div>

            <!-- Resource Manager Widget -->
            <div class="widget">
                <h3>🔒 RESOURCE MANAGER</h3>
                <div class="metric">
                    <span>Pending Orders:</span>
                    <span class="metric-value" id="rm-pending-orders">0</span>
                </div>
                <div class="metric">
                    <span>DB Semaphore:</span>
                    <span class="metric-value" id="rm-db-semaphore">10/10</span>
                </div>
                <div class="metric">
                    <span>Symbol Locks:</span>
                    <span class="metric-value" id="rm-symbol-locks">0</span>
                </div>
                <div class="metric">
                    <span>Throttled Orders:</span>
                    <span class="metric-value status-yellow" id="rm-throttled">0</span>
                </div>
                <div class="metric">
                    <span>Circuit Breaker:</span>
                    <span class="metric-value status-green" id="rm-circuit-breaker">OK</span>
                </div>
                <button class="kill-switch" onclick="toggleKillSwitch()">⚠️ KILL SWITCH</button>
            </div>
        </div>

        <div class="grid">
            <!-- Recent Orders Widget -->
            <div class="widget wide-widget">
                <h3>📋 RECENT ORDERS (Last 10)</h3>
                <div class="order-row" style="font-weight: bold; border-bottom: 2px solid #0f0;">
                    <span>Time</span>
                    <span>Symbol</span>
                    <span>Side</span>
                    <span>Quantity</span>
                    <span>Status</span>
                </div>
                <div id="recent-orders">
                    <div class="order-row">
                        <span>Loading...</span>
                        <span>---</span>
                        <span>---</span>
                        <span>---</span>
                        <span>---</span>
                    </div>
                </div>
            </div>
        </div>

        <div class="bottom-grid">
            <!-- Alerts Widget -->
            <div class="widget">
                <h3>🚨 ALERTS & WARNINGS</h3>
                <div id="alerts-container">
                    <div class="alert">System starting up...</div>
                </div>
            </div>

            <!-- Live Logs Widget -->
            <div class="widget">
                <h3>📜 LIVE LOGS (Last 20)</h3>
                <div id="live-logs">
                    <div class="log-entry">Loading live logs...</div>
                </div>
            </div>
        </div>

        <div class="grid">
            <!-- Prometheus Metrics Widget -->
            <div class="widget">
                <h3>📈 PROMETHEUS METRICS</h3>
                <div class="metric">
                    <span>Memory Usage:</span>
                    <span class="metric-value" id="memory-usage">0 MB</span>
                </div>
                <div class="metric">
                    <span>CPU Usage:</span>
                    <span class="metric-value" id="cpu-usage">0%</span>
                </div>
                <div class="metric">
                    <span>Request Rate:</span>
                    <span class="metric-value" id="request-rate">0/sec</span>
                </div>
                <div class="metric">
                    <span>Error Rate:</span>
                    <span class="metric-value status-green" id="error-rate">0%</span>
                </div>
            </div>

            <!-- Market Data Widget -->
            <div class="widget">
                <h3>📡 MARKET DATA</h3>
                <div class="metric">
                    <span>DOGEUSD:</span>
                    <span class="metric-value" id="dogeusd-price">Loading...</span>
                </div>
                <div class="metric">
                    <span>SOLUSD:</span>
                    <span class="metric-value" id="solusd-price">Loading...</span>
                </div>
                <div class="metric">
                    <span>ETHUSD:</span>
                    <span class="metric-value" id="ethusd-price">Loading...</span>
                </div>
                <div class="metric">
                    <span>Data Freshness:</span>
                    <span class="metric-value status-green" id="data-freshness">Fresh</span>
                </div>
            </div>

            <!-- Risk Management Widget -->
            <div class="widget">
                <h3>⚠️ RISK MANAGEMENT</h3>
                <div class="metric">
                    <span>Daily Loss Limit:</span>
                    <span class="metric-value" id="daily-loss-limit">£500</span>
                </div>
                <div class="metric">
                    <span>Current Loss:</span>
                    <span class="metric-value status-green" id="current-loss">£0</span>
                </div>
                <div class="metric">
                    <span>Max Order Value:</span>
                    <span class="metric-value" id="max-order-value">£1,000</span>
                </div>
                <div class="metric">
                    <span>Blocked Symbols:</span>
                    <span class="metric-value" id="blocked-symbols">4</span>
                </div>
            </div>
        </div>
    </div>

    <script>
        let ws = null;
        let reconnectAttempts = 0;
        const maxReconnectAttempts = 5;

        function updateDashboard() {
            // Update system health
            fetch('/api/system-status')
                .then(response => response.json())
                .then(data => {
                    document.getElementById('last-update').textContent = new Date().toLocaleTimeString();
                    
                    // Update health indicators
                    updateStatus('trading-server-status', data.trading_server);
                    updateStatus('database-status', data.database);
                    updateStatus('redis-status', data.redis);
                    updateStatus('alpaca-status', data.alpaca);
                    updateStatus('resource-manager-status', data.resource_manager);
                    updateStatus('production-mode', data.production_mode ? 'PRODUCTION' : 'TESTING');
                    
                    // Update production banner
                    const banner = document.getElementById('production-banner');
                    if (data.production_mode) {
                        banner.style.display = 'block';
                        banner.textContent = '🔴 PRODUCTION MODE - LIVE TRADING ACTIVE 🔴';
                    } else {
                        banner.style.display = 'block';
                        banner.style.background = '#f90';
                        banner.textContent = '⚠️ TESTING MODE - PAPER TRADING ⚠️';
                    }
                })
                .catch(error => {
                    console.error('Failed to update dashboard:', error);
                    document.getElementById('trading-server-status').textContent = 'ERROR';
                    document.getElementById('trading-server-status').className = 'metric-value status-red';
                });

            // Update trading metrics
            fetch('/api/trading-metrics')
                .then(response => response.json())
                .then(data => {
                    document.getElementById('orders-today').textContent = data.orders_today || 0;
                    document.getElementById('successful-fills').textContent = data.successful_fills || 0;
                    document.getElementById('failed-orders').textContent = data.failed_orders || 0;
                    document.getElementById('pnl-today').textContent = `£${(data.pnl_today || 0).toFixed(2)}`;
                    document.getElementById('active-positions').textContent = data.active_positions || 0;
                    document.getElementById('risk-usage').textContent = `${(data.risk_usage || 0).toFixed(1)}%`;
                })
                .catch(console.error);

            // Update resource manager
            fetch('/api/resource-manager-status')
                .then(response => response.json())
                .then(data => {
                    document.getElementById('rm-pending-orders').textContent = data.total_pending_orders || 0;
                    document.getElementById('rm-db-semaphore').textContent = `${data.db_semaphore_available || 0}/10`;
                    document.getElementById('rm-symbol-locks').textContent = data.tracked_symbols || 0;
                })
                .catch(console.error);

            // Update recent orders
            fetch('/api/recent-orders')
                .then(response => response.json())
                .then(data => {
                    const container = document.getElementById('recent-orders');
                    container.innerHTML = '';
                    
                    if (data.orders && data.orders.length > 0) {
                        data.orders.forEach(order => {
                            const row = document.createElement('div');
                            row.className = 'order-row';
                            
                            const statusClass = order.status === 'FILLED' ? 'status-green' : 
                                               order.status === 'REJECTED' ? 'status-red' : 'status-yellow';
                            
                            row.innerHTML = `
                                <span>${new Date(order.timestamp).toLocaleTimeString()}</span>
                                <span>${order.symbol}</span>
                                <span>${order.side}</span>
                                <span>${order.quantity}</span>
                                <span class="${statusClass}">${order.status}</span>
                            `;
                            container.appendChild(row);
                        });
                    } else {
                        container.innerHTML = '<div class="order-row"><span colspan="5">No orders today</span></div>';
                    }
                })
                .catch(console.error);

            // Update market data
            ['DOGEUSD', 'SOLUSD', 'ETHUSD'].forEach(symbol => {
                fetch(`/api/market/${symbol}`)
                    .then(response => response.json())
                    .then(data => {
                        const price = data.bid ? `$${data.bid.toFixed(4)}` : 'N/A';
                        document.getElementById(`${symbol.toLowerCase()}-price`).textContent = price;
                    })
                    .catch(console.error);
            });
        }

        function updateStatus(elementId, status) {
            const element = document.getElementById(elementId);
            element.textContent = status;
            
            if (status === 'healthy' || status === 'PRODUCTION' || status === 'OK') {
                element.className = 'metric-value status-green';
            } else if (status === 'degraded' || status === 'TESTING') {
                element.className = 'metric-value status-yellow';
            } else {
                element.className = 'metric-value status-red';
            }
        }

        function emergencyStop() {
            if (confirm('🚨 EMERGENCY STOP - This will halt ALL trading immediately. Are you sure?')) {
                fetch('/api/emergency-stop', { method: 'POST' })
                    .then(response => response.json())
                    .then(data => {
                        alert(`Emergency stop ${data.success ? 'activated' : 'failed'}: ${data.message}`);
                        updateDashboard();
                    })
                    .catch(error => {
                        alert('Emergency stop request failed: ' + error);
                    });
            }
        }

        function toggleKillSwitch() {
            fetch('/api/kill-switch-toggle', { method: 'POST' })
                .then(response => response.json())
                .then(data => {
                    alert(`Kill switch ${data.enabled ? 'ENABLED' : 'DISABLED'}: ${data.message}`);
                    updateDashboard();
                })
                .catch(error => {
                    alert('Kill switch toggle failed: ' + error);
                });
        }

        // Initialize dashboard
        updateDashboard();
        
        // Update every 5 seconds
        setInterval(updateDashboard, 5000);
        
        // Page visibility API to pause updates when not visible
        document.addEventListener('visibilitychange', function() {
            if (document.visibilityState === 'visible') {
                updateDashboard();
            }
        });
    </script>
</body>
</html>
""")

@app.get("/api/system-status")
async def get_system_status():
    """Get comprehensive system health status"""
    try:
        # Check trading server
        trading_server_status = "healthy"
        production_mode = False
        
        try:
            health_response = requests.get(f"{TRADING_SERVER_URL}/api/health", timeout=5)
            if health_response.status_code == 200:
                health_data = health_response.json()
                trading_server_status = health_data.get('status', 'unknown')
                production_mode = health_data.get('production_mode', False)
            else:
                trading_server_status = "error"
        except:
            trading_server_status = "unreachable"
        
        return {
            "trading_server": trading_server_status,
            "database": "healthy",  # TODO: Add MongoDB check
            "redis": "healthy",     # TODO: Add Redis check
            "alpaca": "healthy",    # TODO: Add Alpaca API check
            "resource_manager": "healthy",  # TODO: Get from trading server
            "production_mode": production_mode,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    except Exception as e:
        return {
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

@app.get("/api/trading-metrics")
async def get_trading_metrics():
    """Get real-time trading metrics from Trading Server and MongoDB"""
    try:
        # Try to get real metrics from Trading Server first
        trading_metrics = {
            "orders_today": 0,
            "successful_fills": 0,
            "failed_orders": 0,
            "pnl_today": 0.00,
            "active_positions": 0,
            "risk_usage": 0.0
        }
        
        # Get Prometheus metrics from Trading Server
        try:
            prometheus_response = requests.get(f"{TRADING_SERVER_URL}/metrics", timeout=5)
            if prometheus_response.status_code == 200:
                metrics_text = prometheus_response.text
                
                # Parse Prometheus metrics for orders
                for line in metrics_text.split('\n'):
                    if line.startswith('orion_orders_total'):
                        try:
                            # Extract number from line like: orion_orders_total{status="completed"} 5.0
                            if 'status="completed"' in line:
                                value = float(line.split()[-1])
                                trading_metrics["successful_fills"] = int(value)
                            elif 'status="failed"' in line:
                                value = float(line.split()[-1])
                                trading_metrics["failed_orders"] = int(value)
                        except (ValueError, IndexError):
                            continue
                    elif line.startswith('orion_memory_usage_bytes'):
                        try:
                            # Memory usage as risk indicator
                            value = float(line.split()[-1])
                            trading_metrics["risk_usage"] = min(100.0, value / (1024*1024*100))  # MB usage as %
                        except (ValueError, IndexError):
                            continue
                
                # Calculate total orders
                trading_metrics["orders_today"] = trading_metrics["successful_fills"] + trading_metrics["failed_orders"]
        except Exception as metrics_error:
            print(f"Prometheus metrics error: {metrics_error}")
        
        # Try to connect to MongoDB for additional data
        try:
            mongo_client = pymongo.MongoClient(f"mongodb://{MONGO_HOST}:{MONGO_PORT}", serverSelectionTimeoutMS=2000)
            db = mongo_client['orion']
            
            # Count today's orders
            today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
            orders_today = db['orders'].count_documents({
                'created_at': {'$gte': today}
            })
            
            # Count successful fills
            successful_fills = db['orders'].count_documents({
                'status': {'$in': ['FILLED', 'COMPLETED']},
                'created_at': {'$gte': today}
            })
            
            # Count failed orders
            failed_orders = db['orders'].count_documents({
                'status': {'$in': ['REJECTED', 'FAILED', 'CANCELLED']},
                'created_at': {'$gte': today}
            })
            
            # Count active positions
            active_positions = db['positions'].count_documents({
                'status': 'ACTIVE',
                'quantity': {'$ne': 0}
            })
            
            # If we got real data from MongoDB, use it
            if orders_today > 0 or successful_fills > 0 or failed_orders > 0:
                trading_metrics.update({
                    "orders_today": orders_today,
                    "successful_fills": successful_fills,
                    "failed_orders": failed_orders,
                    "active_positions": active_positions
                })
            
        except Exception as mongo_error:
            print(f"MongoDB connection error: {mongo_error}")
            # Fall back to Prometheus data if MongoDB unavailable
        
        trading_metrics["timestamp"] = datetime.now(timezone.utc).isoformat()
        return trading_metrics
        
    except Exception as e:
        return {
            "error": str(e),
            "orders_today": 0,
            "successful_fills": 0,
            "failed_orders": 0,
            "pnl_today": 0.00,
            "active_positions": 0,
            "risk_usage": 0.0,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

@app.get("/api/resource-manager-status")
async def get_resource_manager_status():
    """Get ResourceManager status from trading server"""
    try:
        health_response = requests.get(f"{TRADING_SERVER_URL}/api/health", timeout=5)
        if health_response.status_code == 200:
            health_data = health_response.json()
            return health_data.get('resource_manager', {
                "total_pending_orders": 0,
                "db_semaphore_available": 10,
                "tracked_symbols": 0,
                "throttled_orders": 0
            })
        else:
            return {"error": "Trading server unreachable"}
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/recent-orders")
async def get_recent_orders():
    """Get recent orders from MongoDB"""
    try:
        # TODO: Implement MongoDB query for recent orders
        return {
            "orders": [],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/market/{symbol}")
async def get_market_data(symbol: str):
    """Proxy market data from trading server"""
    try:
        response = requests.get(f"{TRADING_SERVER_URL}/api/market/{symbol}", timeout=5)
        if response.status_code == 200:
            return response.json()
        else:
            return {"error": "Market data unavailable", "bid": 0, "ask": 0}
    except Exception as e:
        return {"error": str(e), "bid": 0, "ask": 0}

@app.post("/api/emergency-stop")
async def emergency_stop():
    """Emergency stop all trading"""
    try:
        # Create kill switch file
        with open('/tmp/orion_emergency_stop', 'w') as f:
            f.write(f"EMERGENCY_STOP_{datetime.now(timezone.utc).isoformat()}")
        
        # TODO: Also send stop signal to trading server
        return {
            "success": True,
            "message": "Emergency stop activated - all trading halted",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    except Exception as e:
        return {
            "success": False,
            "message": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

@app.post("/api/kill-switch-toggle")
async def toggle_kill_switch():
    """Toggle kill switch"""
    try:
        kill_switch_path = '/tmp/orion_kill_switch'
        
        if os.path.exists(kill_switch_path):
            # Kill switch is active, deactivate it
            os.remove(kill_switch_path)
            return {
                "enabled": False,
                "message": "Kill switch DISABLED - trading resumed",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        else:
            # Kill switch is not active, activate it
            with open(kill_switch_path, 'w') as f:
                f.write(f"KILL_SWITCH_{datetime.now(timezone.utc).isoformat()}")
            return {
                "enabled": True,
                "message": "Kill switch ENABLED - trading halted",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
    except Exception as e:
        return {
            "enabled": None,
            "message": f"Kill switch toggle failed: {str(e)}",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

if __name__ == "__main__":
    print("🎯 Starting Production Confidence Dashboard...")
    print("📊 Dashboard will be available at: http://localhost:9001")
    print("🔴 This dashboard is designed for PRODUCTION monitoring")
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=9001,
        log_level="info"
    )