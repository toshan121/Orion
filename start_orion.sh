#!/bin/bash

echo "============================================================"
echo "🚀 ORION TRADING SYSTEM - PRODUCTION STARTUP"
echo "============================================================"
echo "Pipeline: Oracle → OMS → Risk → SOR → Broker → TCA"
echo "============================================================"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Parse arguments
TEST_MODE=false
ORACLE_INTERVAL=30

while [[ $# -gt 0 ]]; do
    case $1 in
        --test)
            TEST_MODE=true
            shift
            ;;
        --interval)
            ORACLE_INTERVAL="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            echo "Usage: $0 [--test] [--interval SECONDS]"
            exit 1
            ;;
    esac
done

if [ "$TEST_MODE" = true ]; then
    echo -e "${YELLOW}⚡ RUNNING IN TEST MODE - Oracle will generate signals${NC}"
    echo -e "${YELLOW}   Interval: ${ORACLE_INTERVAL} seconds${NC}"
fi

# Check prerequisites
echo -e "\n📋 Checking prerequisites..."

# Check Python venv
if [ ! -d "venv" ]; then
    echo -e "${RED}❌ Virtual environment not found${NC}"
    exit 1
fi

# Activate venv
source venv/bin/activate

# Check Redis
if ! redis-cli ping > /dev/null 2>&1; then
    echo -e "${YELLOW}⚠️ Redis not running, attempting to start...${NC}"
    redis-server --daemonize yes
    sleep 2
    if ! redis-cli ping > /dev/null 2>&1; then
        echo -e "${RED}❌ Failed to start Redis${NC}"
        exit 1
    fi
fi
echo -e "${GREEN}✅ Redis is running${NC}"

# Check MongoDB
if ! mongosh --eval "db.adminCommand('ping')" > /dev/null 2>&1; then
    echo -e "${RED}❌ MongoDB is not running${NC}"
    echo "Please start MongoDB first"
    exit 1
fi
echo -e "${GREEN}✅ MongoDB is running${NC}"

# Check IB Gateway
if ! nc -zv 192.168.0.15 4002 > /dev/null 2>&1; then
    echo -e "${YELLOW}⚠️ IB Gateway not detected on 192.168.0.15:4002${NC}"
    echo "Please ensure IB Gateway is running with API enabled"
else
    echo -e "${GREEN}✅ IB Gateway detected on 192.168.0.15:4002${NC}"
fi

# Kill existing services
echo -e "\n🛑 Stopping existing services..."
pkill -f "python.*oms_service" 2>/dev/null
pkill -f "python.*risk_manager_redis" 2>/dev/null
pkill -f "python.*simple_sor" 2>/dev/null
pkill -f "python.*broker_gateway" 2>/dev/null
pkill -f "python.*tca_validator" 2>/dev/null
pkill -f "python.*test_oracle" 2>/dev/null
sleep 2

# Create logs directory
mkdir -p logs

# Function to run service in background but show output
run_service() {
    local name=$1
    local script=$2
    local log_file=$3
    
    echo -e "\n${BLUE}Starting $name...${NC}"
    python -u $script 2>&1 | tee logs/$log_file | sed "s/^/[$name] /" &
    echo $! > /tmp/${name}.pid
    sleep 2
    
    # Check if still running
    if ps -p $(cat /tmp/${name}.pid) > /dev/null; then
        echo -e "${GREEN}✅ $name started (PID: $(cat /tmp/${name}.pid))${NC}"
    else
        echo -e "${RED}❌ $name failed to start${NC}"
        echo "Check logs/$log_file for details"
        # Kill all services and exit
        pkill -f "python.*service|python.*manager|python.*validator|python.*oracle"
        exit 1
    fi
}

# Clear screen for clean output
clear

echo "============================================================"
echo "🚀 STARTING ORION SERVICES WITH LIVE OUTPUT"
echo "============================================================"
echo ""

# Start services in order with visible output
run_service "OMS" "services/oms/oms_service.py" "oms.log"
run_service "RISK" "services/risk_manager/risk_manager_redis.py" "risk_manager.log"
run_service "SOR" "services/sor/simple_sor.py" "sor.log"
run_service "BROKER" "services/broker_gateway/broker_gateway_ezib.py" "broker_gateway.log"
run_service "TCA" "services/validation/tca_validator.py" "tca_validator.log"

# Start Oracle in test mode
if [ "$TEST_MODE" = true ]; then
    echo -e "\n${YELLOW}Starting Test Oracle...${NC}"
    python -u services/oracle/test_oracle.py --interval $ORACLE_INTERVAL 2>&1 | tee logs/oracle.log | sed "s/^/[ORACLE] /" &
    echo $! > /tmp/oracle.pid
    sleep 1
    if ps -p $(cat /tmp/oracle.pid) > /dev/null; then
        echo -e "${GREEN}✅ Oracle started (PID: $(cat /tmp/oracle.pid))${NC}"
    fi
fi

echo ""
echo "============================================================"
echo "📊 SYSTEM STATUS"
echo "============================================================"

# Check Redis channels
echo -e "\n📡 Active Redis Channels:"
redis-cli PUBSUB CHANNELS "orion:*" | while read channel; do
    echo "   • $channel"
done

# Check OMS health
echo -e "\n🏥 Service Health:"
if curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo -e "   OMS API: ${GREEN}✅ Healthy${NC}"
else
    echo -e "   OMS API: ${YELLOW}⚠️ Not responding${NC}"
fi

echo ""
echo "============================================================"
echo "📝 COMMANDS"
echo "============================================================"
echo ""
echo "# Monitor MongoDB trades:"
echo "watch -n 2 'mongosh orion --eval \"db.trades.find().sort({created_at: -1}).limit(3)\"'"
echo ""
echo "# Watch Redis messages:"
echo "redis-cli PSUBSCRIBE 'orion:*'"
echo ""
echo "# Stop all services:"
echo "pkill -f 'python.*(service|manager|validator|sor|gateway|oracle)'"
echo ""
echo "============================================================"

if [ "$TEST_MODE" = true ]; then
    echo -e "${YELLOW}🔮 TEST MODE ACTIVE${NC}"
    echo -e "${YELLOW}Oracle will generate signals every ${ORACLE_INTERVAL} seconds${NC}"
    echo ""
    echo "============================================================"
fi

echo -e "${GREEN}✅ ORION SYSTEM READY${NC}"
echo "============================================================"
echo ""
echo "📺 WATCHING LIVE OUTPUT (Press Ctrl+C to stop monitoring):"
echo "============================================================"
echo ""

# Wait and show output
wait