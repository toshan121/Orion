#!/bin/bash

#############################################################
# Orion Trading System - All Day Trading Startup Script
# This script starts the trading system for continuous operation
# It will trade all day with mixed liquid/illiquid stocks
#############################################################

set -e  # Exit on error

echo "=================================================="
echo "🚀 ORION TRADING SYSTEM - ALL DAY STARTUP"
echo "=================================================="
echo "Time: $(date)"
echo ""

# Kill any zombie IB processes first
echo "🔪 Killing zombie IB processes..."
pkill -f ib_insync || true
pkill -f broker_gateway || true
sleep 2

# Check if TWS is running
echo "✅ Checking TWS connection..."
if ! nc -z localhost 7497; then
    echo "❌ ERROR: TWS is not running on port 7497"
    echo "Please start TWS Paper Trading and configure:"
    echo "  - API Settings -> Socket port: 7497"
    echo "  - API Settings -> Enable ActiveX and Socket Clients"
    exit 1
fi
echo "✅ TWS is running on port 7497"

# Check MongoDB
echo "✅ Checking MongoDB..."
if ! nc -z localhost 27017; then
    echo "❌ ERROR: MongoDB is not running on port 27017"
    echo "Please start MongoDB first"
    exit 1
fi
echo "✅ MongoDB is running"

# Check Redis
echo "✅ Checking Redis..."
if ! nc -z localhost 6379; then
    echo "⚠️  WARNING: Redis is not running - starting it now..."
    redis-server --daemonize yes
    sleep 2
fi
echo "✅ Redis is running"

# Clean up old logs
echo "📝 Rotating logs..."
if [ -f broker_gateway.log ]; then
    mv broker_gateway.log "logs/broker_gateway_$(date +%Y%m%d_%H%M%S).log" 2>/dev/null || true
fi
if [ -f all_day_trading.log ]; then
    mv all_day_trading.log "logs/all_day_trading_$(date +%Y%m%d_%H%M%S).log" 2>/dev/null || true
fi
mkdir -p logs reports

# Activate virtual environment
VENV_PATH="/Users/toshan/PycharmProjects/Orion/venv"
PYTHON="${VENV_PATH}/bin/python"

# Start broker gateway
echo ""
echo "🏦 Starting Broker Gateway..."
cd /Users/toshan/PycharmProjects/Orion
nohup ${PYTHON} services/broker_gateway/broker_gateway_redis.py > broker_gateway.log 2>&1 &
BROKER_PID=$!
echo "Broker Gateway PID: $BROKER_PID"
sleep 5

# Verify broker gateway is running
if ! ps -p $BROKER_PID > /dev/null; then
    echo "❌ ERROR: Broker Gateway failed to start"
    echo "Check broker_gateway.log for errors"
    exit 1
fi

# Test connection
echo "🔗 Testing broker connection..."
${PYTHON} -c "
import redis
r = redis.Redis(host='localhost', port=6379, decode_responses=True)
r.set('orion:test', 'connected')
print('✅ Redis connection successful')
" || { echo "❌ Redis connection failed"; exit 1; }

echo ""
echo "=================================================="
echo "🎯 STARTING ALL-DAY TRADING ENGINE"
echo "=================================================="

# Start the all-day trading script
echo "📊 Trading Configuration:"
echo "  - Liquid stocks: SPY, QQQ, AAPL, NVDA, TSLA"
echo "  - Illiquid stocks: ARCC, STAG, PSEC, MAIN, GAIN"
echo "  - Algorithms: All 5 (rotating)"
echo "  - Trade interval: 5-10 minutes"
echo "  - Max order size: 100 shares"
echo "  - Daily loss limit: $5,000"
echo ""

# Run the all-day trading script
echo "🚀 Starting trading engine..."
${PYTHON} run_all_day_trading.py 2>&1 | tee -a all_day_trading.log &
TRADING_PID=$!
echo "Trading Engine PID: $TRADING_PID"

# Wait a moment to ensure it starts
sleep 3

# Verify trading engine is running
if ! ps -p $TRADING_PID > /dev/null; then
    echo "❌ ERROR: Trading engine failed to start"
    echo "Check all_day_trading.log for errors"
    exit 1
fi

echo ""
echo "=================================================="
echo "✅ SYSTEM STARTED SUCCESSFULLY"
echo "=================================================="
echo ""
echo "📊 Monitor trading with:"
echo "  tail -f all_day_trading.log"
echo ""
echo "📈 Check positions with:"
echo "  ${PYTHON} verify_mongodb_trades.py"
echo ""
echo "📑 Generate reports with:"
echo "  ${PYTHON} generate_recent_trades_report.py"
echo ""
echo "🛑 Emergency stop:"
echo "  touch /tmp/orion_kill_switch"
echo ""
echo "PIDs saved to: trading_pids.txt"
echo "Broker Gateway: $BROKER_PID" > trading_pids.txt
echo "Trading Engine: $TRADING_PID" >> trading_pids.txt

echo ""
echo "🎯 Trading will continue throughout the day"
echo "📊 End-of-day report will be generated automatically"
echo ""
echo "Happy Trading! 🚀"