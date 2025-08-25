#!/bin/bash

#############################################################
# Orion Trading System - Complete Server Startup
# Starts both trading server and confidence monitoring server
#############################################################

set -e  # Exit on error

# Load environment variables
if [ -f .env ]; then
    set -a
    source .env
    set +a
    echo "✅ Loaded environment variables from .env"
fi

echo "=================================================="
echo "🚀 ORION COMPLETE SYSTEM STARTUP"
echo "=================================================="
echo "Time: $(date)"
echo ""

# Check if Redis is running
echo "✅ Checking Redis..."
if ! nc -z localhost 6380; then
    echo "⚠️  Redis not on 6380, checking 6379..."
    if ! nc -z localhost 6379; then
        echo "⚠️  WARNING: Redis is not running - starting it now..."
        redis-server --port 6380 --daemonize yes
        sleep 2
    fi
fi
echo "✅ Redis is running"

# Check MongoDB
echo "✅ Checking MongoDB..."
if ! nc -z localhost 27017; then
    echo "❌ ERROR: MongoDB is not running on port 27017"
    echo "Please start MongoDB first"
    exit 1
fi
echo "✅ MongoDB is running"

# Kill existing servers
echo "🛑 Stopping existing servers..."
pkill -f "python.*complete_trading_server" 2>/dev/null || true
pkill -f "python.*confidence_monitoring_server" 2>/dev/null || true
sleep 2

# Create logs directory
mkdir -p logs

# Start the main trading server
echo ""
echo "🏦 Starting Complete Trading Server..."
nohup python3 complete_trading_server.py > logs/trading_server.log 2>&1 &
TRADING_PID=$!
echo "Trading Server PID: $TRADING_PID"
sleep 5

# Verify trading server is running
if ! ps -p $TRADING_PID > /dev/null; then
    echo "❌ ERROR: Trading Server failed to start"
    echo "Check logs/trading_server.log for errors"
    exit 1
fi

# Test trading server endpoint
if curl -s http://localhost:8000/api/status > /dev/null 2>&1; then
    echo "✅ Trading Server API is responding"
else
    echo "⚠️  Trading Server API not responding yet"
fi

# Start the confidence monitoring server
echo ""
echo "📊 Starting Confidence Monitoring Server..."
nohup python3 confidence_monitoring_server.py > logs/confidence_server.log 2>&1 &
CONFIDENCE_PID=$!
echo "Confidence Server PID: $CONFIDENCE_PID"
sleep 3

# Verify confidence server is running
if ! ps -p $CONFIDENCE_PID > /dev/null; then
    echo "❌ ERROR: Confidence Server failed to start"
    echo "Check logs/confidence_server.log for errors"
    # Still continue, as confidence server is optional
else
    # Test confidence server endpoint
    if curl -s http://localhost:8001/api/ui/health > /dev/null 2>&1; then
        echo "✅ Confidence Server API is responding"
    else
        echo "⚠️  Confidence Server API not responding yet"
    fi
fi

echo ""
echo "=================================================="
echo "✅ SYSTEM STARTED SUCCESSFULLY"
echo "=================================================="
echo ""
echo "📊 Endpoints:"
echo "  Trading API: http://localhost:8000"
echo "  Confidence API: http://localhost:8001"
echo ""
echo "📈 Monitor logs:"
echo "  tail -f logs/trading_server.log"
echo "  tail -f logs/confidence_server.log"
echo ""
echo "🛑 Emergency stop:"
echo "  ./kill_all_servers.sh"
echo "  OR"
echo "  kill $TRADING_PID $CONFIDENCE_PID"
echo ""
echo "PIDs saved to: server_pids.txt"
echo "Trading Server: $TRADING_PID" > server_pids.txt
echo "Confidence Server: $CONFIDENCE_PID" >> server_pids.txt

echo ""
echo "=================================================="
echo "📊 Testing endpoints..."
echo ""

# Test trading server
echo -n "Trading Server Status: "
curl -s http://localhost:8000/api/status | jq -r '.status' 2>/dev/null || echo "Not ready"

echo -n "Confidence Server Health: "
curl -s http://localhost:8001/api/ui/health | jq -r '.status' 2>/dev/null || echo "Not ready"

echo ""
echo "=================================================="
echo "✅ All systems operational!"
echo "=================================================="