#!/bin/bash

echo "🚀 STARTING ORION TRADING SYSTEM WITH LEAN-MONITOR-2 INTEGRATION"
echo "================================================================="

# Colors for better output
GREEN='\033[0;32m'
BLUE='\033[0;34m' 
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Function to check if a process is running
check_process() {
    local pid_file=$1
    local name=$2
    if [ -f "$pid_file" ]; then
        local pid=$(cat "$pid_file")
        if kill -0 "$pid" 2>/dev/null; then
            echo -e "${GREEN}✅ $name is running (PID: $pid)${NC}"
            return 0
        else
            echo -e "${YELLOW}⚠️  Stale PID file for $name, removing...${NC}"
            rm -f "$pid_file"
        fi
    fi
    echo -e "${RED}❌ $name is not running${NC}"
    return 1
}

# Function to start a service in background and save PID
start_service() {
    local command=$1
    local name=$2
    local pid_file=$3
    local log_file=$4
    
    echo -e "${BLUE}🔧 Starting $name...${NC}"
    
    # Start the service in background
    nohup $command > "$log_file" 2>&1 &
    local pid=$!
    
    # Save PID to file
    echo $pid > "$pid_file"
    
    # Wait a moment and check if it's still running
    sleep 2
    if kill -0 "$pid" 2>/dev/null; then
        echo -e "${GREEN}✅ $name started successfully (PID: $pid)${NC}"
        return 0
    else
        echo -e "${RED}❌ Failed to start $name${NC}"
        rm -f "$pid_file"
        return 1
    fi
}

# Create directories for logs and PIDs
mkdir -p logs
mkdir -p pids

echo -e "${YELLOW}📋 CHECKING PREREQUISITES...${NC}"

# Check Python virtual environment
if [ ! -d "venv" ]; then
    echo -e "${RED}❌ Virtual environment not found. Please run: python3 -m venv venv${NC}"
    exit 1
fi

# Activate virtual environment
source venv/bin/activate
echo -e "${GREEN}✅ Virtual environment activated${NC}"

# Check MongoDB connection
echo -e "${BLUE}🔍 Checking MongoDB connection...${NC}"
python3 -c "import pymongo; client = pymongo.MongoClient('mongodb://localhost:27017'); client.admin.command('ismaster'); print('MongoDB: Connected')" 2>/dev/null
if [ $? -eq 0 ]; then
    echo -e "${GREEN}✅ MongoDB is accessible${NC}"
else
    echo -e "${YELLOW}⚠️  MongoDB connection failed (may impact data storage)${NC}"
fi

# Check Redis connection  
echo -e "${BLUE}🔍 Checking Redis connection...${NC}"
python3 -c "import redis; r = redis.Redis(host='192.168.0.32', port=6379); r.ping(); print('Redis: Connected')" 2>/dev/null
if [ $? -eq 0 ]; then
    echo -e "${GREEN}✅ Redis is accessible${NC}"
else
    echo -e "${YELLOW}⚠️  Redis connection failed (may impact market data)${NC}"
fi

echo ""
echo -e "${YELLOW}🚀 STARTING ORION SERVICES...${NC}"

# 1. Start Unified Streaming Collector for lean-monitor-2
echo ""
echo -e "${BLUE}📡 Starting Orion Unified Streaming Collector...${NC}"
echo "   📊 Captures ALL system messages for lean-monitor-2 visualization"
echo "   🧠 LEAN, Risk, OMS, SOR, Position, TCA, Alerts, Monitor, Broker, Market"
start_service "python3 orion_unified_streaming_collector.py" \
              "Orion Streaming Collector" \
              "pids/streaming_collector.pid" \
              "logs/streaming_collector.log"

if [ $? -ne 0 ]; then
    echo -e "${RED}❌ Failed to start streaming collector${NC}"
    echo "   Try running manually: python3 orion_unified_streaming_collector.py"
    exit 1
fi

# Wait for streaming collector to initialize
echo -e "${BLUE}⏳ Waiting for streaming collector to initialize...${NC}"
sleep 5

# 2. Start Main Trading Server  
echo ""
echo -e "${BLUE}💼 Starting Main Trading Server...${NC}"
echo "   📈 Complete trading system (OMS, Risk, SOR, Position, TCA, Alerts, Monitor, Broker)"
start_service "PYTHONNET_RUNTIME=coreclr python3 complete_trading_server.py" \
              "Main Trading Server" \
              "pids/trading_server.pid" \
              "logs/trading_server.log"

if [ $? -ne 0 ]; then
    echo -e "${RED}❌ Failed to start trading server${NC}"
    echo "   Try running manually: PYTHONNET_RUNTIME=coreclr python3 complete_trading_server.py"
    exit 1
fi

# 3. Start Web Dashboard
echo ""
echo -e "${BLUE}🌐 Starting Web Dashboard...${NC}"
echo "   📊 Algorithm execution UI, charts, monitoring interface"
start_service "PYTHONNET_RUNTIME=coreclr python3 trading_webapp.py" \
              "Web Dashboard" \
              "pids/webapp.pid" \
              "logs/webapp.log"

if [ $? -ne 0 ]; then
    echo -e "${RED}❌ Failed to start web dashboard${NC}"
    echo "   Try running manually: PYTHONNET_RUNTIME=coreclr python3 trading_webapp.py"
    exit 1
fi

# Wait for all services to fully initialize
echo ""
echo -e "${BLUE}⏳ Waiting for all services to initialize...${NC}"
sleep 10

# Check service status
echo ""
echo -e "${YELLOW}📊 SERVICE STATUS CHECK...${NC}"
check_process "pids/streaming_collector.pid" "Orion Streaming Collector"
check_process "pids/trading_server.pid" "Main Trading Server"
check_process "pids/webapp.pid" "Web Dashboard"

echo ""
echo -e "${GREEN}🎉 ORION TRADING SYSTEM WITH LEAN-MONITOR-2 INTEGRATION STARTED!${NC}"
echo "================================================================="
echo ""
echo -e "${YELLOW}📡 UNIFIED STREAMING SYSTEM:${NC}"
echo "   🎯 Streaming Collector: Running on localhost:8888"
echo "   📊 MongoDB Collection: orion_packets (lean-monitor-2 compatible)"
echo "   🧠 Capturing: LEAN, Risk, OMS, SOR, Position, TCA, Alerts, Monitor, Broker, Market"
echo ""
echo -e "${YELLOW}🔗 WEB INTERFACES:${NC}"
echo "   • Trading Server API:  http://localhost:8000"
echo "   • Web Dashboard:       http://localhost:8080"
echo "   • Algorithm Execution: http://localhost:8080/algo-execution"
echo "   • System Monitoring:   http://localhost:8080/dashboard"
echo ""
echo -e "${YELLOW}📊 MONITORING:${NC}"
echo "   • Grafana (if started): http://localhost:3000 (admin/orion123)"
echo "   • Prometheus:           http://localhost:9090"
echo ""
echo -e "${YELLOW}💡 LEAN-MONITOR-2 INTEGRATION:${NC}"
echo "   📁 Desktop App: lean-monitor-2-macos.rar (downloaded)"
echo "   🗄️  Data Source: mongodb://localhost:27017/orion/orion_packets"
echo "   📊 Packet Format: Enhanced lean-monitor-2 compatible with Orion extensions"
echo "   🎯 Channel Types: lean, risk, oms, sor, position, tca, alerts, monitor, broker, market"
echo ""
echo -e "${YELLOW}📋 LOG FILES:${NC}"
echo "   • Streaming Collector: logs/streaming_collector.log"
echo "   • Trading Server:      logs/trading_server.log" 
echo "   • Web Dashboard:       logs/webapp.log"
echo ""
echo -e "${YELLOW}🛠️  MANAGEMENT COMMANDS:${NC}"
echo "   • View live logs:      tail -f logs/streaming_collector.log"
echo "   • Test streaming:      python3 test_unified_streaming.py"
echo "   • Stop all services:   ./stop_orion_services.sh"
echo "   • Service status:      ps aux | grep python3"
echo ""
echo -e "${GREEN}✅ System ready for production trading with comprehensive monitoring!${NC}"