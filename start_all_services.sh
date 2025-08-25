#!/bin/bash
#
# ORION TRADING SYSTEM - START ALL SERVICES
# Launches complete trading infrastructure
#

echo "=========================================="
echo "ORION TRADING SYSTEM - STARTUP SEQUENCE"
echo "=========================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Kill any existing processes
echo -e "${YELLOW}Cleaning up existing processes...${NC}"
pkill -f complete_trading_server.py
pkill -f trading_webapp.py
pkill -f alpaca_realtime_prices.py
lsof -ti:8000 | xargs kill -9 2>/dev/null
lsof -ti:8080 | xargs kill -9 2>/dev/null
sleep 2

# 1. Start MongoDB (if not running)
echo -e "${GREEN}[1/7] Checking MongoDB...${NC}"
if ! pgrep -x "mongod" > /dev/null; then
    echo "Starting MongoDB..."
    mongod --dbpath /usr/local/var/mongodb --logpath /usr/local/var/log/mongodb/mongo.log --fork
else
    echo "MongoDB already running ✓"
fi

# 2. Start Redis on port 6380 (if not running)
echo -e "${GREEN}[2/7] Checking Redis...${NC}"
if ! redis-cli -p 6380 ping > /dev/null 2>&1; then
    echo "Starting Redis on port 6380..."
    redis-server --port 6380 --daemonize yes
else
    echo "Redis already running on port 6380 ✓"
fi

# 3. Start Alpaca Real-time Market Data Service
echo -e "${GREEN}[3/7] Starting Alpaca Market Data Service...${NC}"
python3 services/market_data/alpaca_realtime_prices.py > logs/alpaca_market_data.log 2>&1 &
ALPACA_PID=$!
echo "Alpaca Market Data Service started (PID: $ALPACA_PID)"

# Wait for market data to initialize
echo "Waiting for market data to initialize..."
sleep 5

# 4. Start Complete Trading Server
echo -e "${GREEN}[4/7] Starting Trading Server...${NC}"
python3 complete_trading_server.py > logs/trading_server.log 2>&1 &
SERVER_PID=$!
echo "Trading Server started (PID: $SERVER_PID)"

# Wait for server to be ready
echo "Waiting for Trading Server to initialize..."
for i in {1..30}; do
    if curl -s http://localhost:8000/api/status > /dev/null; then
        echo "Trading Server ready ✓"
        break
    fi
    sleep 1
done

# 5. Start Web Application
echo -e "${GREEN}[5/7] Starting Web Application...${NC}"
python3 trading_webapp.py > logs/webapp.log 2>&1 &
WEBAPP_PID=$!
echo "Web Application started (PID: $WEBAPP_PID)"

# 6. Optional: Start monitoring services
echo -e "${GREEN}[6/7] Starting Monitoring Services...${NC}"
python3 services/monitoring/lifecycle_tracker.py > logs/lifecycle_tracker.log 2>&1 &
MONITOR_PID=$!
echo "Lifecycle Tracker started (PID: $MONITOR_PID)"

# 7. Verify all services
echo -e "${GREEN}[7/7] Verifying all services...${NC}"
sleep 3

echo ""
echo "=========================================="
echo "SERVICE STATUS CHECK"
echo "=========================================="

# Check each service
if pgrep -f "mongod" > /dev/null; then
    echo -e "MongoDB:              ${GREEN}✓ RUNNING${NC}"
else
    echo -e "MongoDB:              ${RED}✗ NOT RUNNING${NC}"
fi

if redis-cli -p 6380 ping > /dev/null 2>&1; then
    echo -e "Redis (6380):         ${GREEN}✓ RUNNING${NC}"
else
    echo -e "Redis (6380):         ${RED}✗ NOT RUNNING${NC}"
fi

if ps -p $ALPACA_PID > /dev/null 2>&1; then
    echo -e "Alpaca Market Data:   ${GREEN}✓ RUNNING${NC}"
else
    echo -e "Alpaca Market Data:   ${RED}✗ NOT RUNNING${NC}"
fi

if curl -s http://localhost:8000/api/status > /dev/null; then
    echo -e "Trading Server:       ${GREEN}✓ RUNNING${NC}"
else
    echo -e "Trading Server:       ${RED}✗ NOT RUNNING${NC}"
fi

if curl -s http://localhost:8080/api/status > /dev/null; then
    echo -e "Web Application:      ${GREEN}✓ RUNNING${NC}"
else
    echo -e "Web Application:      ${RED}✗ NOT RUNNING${NC}"
fi

echo ""
echo "=========================================="
echo "ACCESS POINTS"
echo "=========================================="
echo -e "${GREEN}Trading Server API:${NC}   http://localhost:8000"
echo -e "${GREEN}Web Application:${NC}      http://localhost:8080"
echo -e "${GREEN}Algorithm Control:${NC}    http://localhost:8080/algo-execution"
echo -e "${GREEN}Real-time Charts:${NC}     http://localhost:8080/charts"
echo -e "${GREEN}System Alerts:${NC}        http://localhost:8080/alerts-page"
echo ""
echo "=========================================="
echo -e "${GREEN}ALL SERVICES STARTED SUCCESSFULLY${NC}"
echo "=========================================="
echo ""
echo "To stop all services, run: ./stop_all_services.sh"
echo "To view logs, check the logs/ directory"
echo ""

# Create logs directory if it doesn't exist
mkdir -p logs

# Save PIDs for shutdown script
echo "ALPACA_PID=$ALPACA_PID" > .service_pids
echo "SERVER_PID=$SERVER_PID" >> .service_pids
echo "WEBAPP_PID=$WEBAPP_PID" >> .service_pids
echo "MONITOR_PID=$MONITOR_PID" >> .service_pids