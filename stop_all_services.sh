#!/bin/bash
#
# ORION TRADING SYSTEM - STOP ALL SERVICES
#

echo "=========================================="
echo "ORION TRADING SYSTEM - SHUTDOWN SEQUENCE"
echo "=========================================="

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${YELLOW}Stopping all services...${NC}"

# Kill by process name
echo "Stopping Trading Server..."
pkill -f complete_trading_server.py

echo "Stopping Web Application..."
pkill -f trading_webapp.py

echo "Stopping Alpaca Market Data..."
pkill -f alpaca_realtime_prices.py

echo "Stopping Monitoring Services..."
pkill -f lifecycle_tracker.py

# Kill by port
echo "Cleaning up ports..."
lsof -ti:8000 | xargs kill -9 2>/dev/null
lsof -ti:8080 | xargs kill -9 2>/dev/null

# Read PIDs if available
if [ -f .service_pids ]; then
    source .service_pids
    [ ! -z "$ALPACA_PID" ] && kill -9 $ALPACA_PID 2>/dev/null
    [ ! -z "$SERVER_PID" ] && kill -9 $SERVER_PID 2>/dev/null
    [ ! -z "$WEBAPP_PID" ] && kill -9 $WEBAPP_PID 2>/dev/null
    [ ! -z "$MONITOR_PID" ] && kill -9 $MONITOR_PID 2>/dev/null
    rm .service_pids
fi

echo ""
echo -e "${GREEN}All services stopped successfully${NC}"
echo "=========================================="