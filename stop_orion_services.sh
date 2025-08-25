#!/bin/bash

echo "🛑 STOPPING ORION TRADING SYSTEM SERVICES"
echo "=========================================="

# Colors for better output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to stop a service by PID file
stop_service() {
    local pid_file=$1
    local name=$2
    
    if [ -f "$pid_file" ]; then
        local pid=$(cat "$pid_file")
        echo -e "${YELLOW}🔄 Stopping $name (PID: $pid)...${NC}"
        
        if kill -0 "$pid" 2>/dev/null; then
            kill "$pid"
            
            # Wait for graceful shutdown
            local count=0
            while kill -0 "$pid" 2>/dev/null && [ $count -lt 10 ]; do
                sleep 1
                count=$((count + 1))
            done
            
            # Force kill if still running
            if kill -0 "$pid" 2>/dev/null; then
                echo -e "${YELLOW}⚠️  Force killing $name...${NC}"
                kill -9 "$pid"
                sleep 1
            fi
            
            if ! kill -0 "$pid" 2>/dev/null; then
                echo -e "${GREEN}✅ $name stopped successfully${NC}"
            else
                echo -e "${RED}❌ Failed to stop $name${NC}"
            fi
        else
            echo -e "${YELLOW}⚠️  $name was not running${NC}"
        fi
        
        rm -f "$pid_file"
    else
        echo -e "${YELLOW}⚠️  No PID file found for $name${NC}"
    fi
}

# Stop all Orion services
echo -e "${YELLOW}🔧 Stopping Orion services...${NC}"

stop_service "pids/webapp.pid" "Web Dashboard"
stop_service "pids/trading_server.pid" "Main Trading Server"
stop_service "pids/streaming_collector.pid" "Orion Streaming Collector"

# Also stop any other Python processes that might be running
echo ""
echo -e "${YELLOW}🔍 Checking for other Orion processes...${NC}"

# Find and stop any remaining Orion-related processes
orion_processes=$(ps aux | grep -E "(complete_trading_server|trading_webapp|orion_unified_streaming|test_unified_streaming)" | grep -v grep | awk '{print $2}')

if [ ! -z "$orion_processes" ]; then
    echo -e "${YELLOW}🔄 Found additional Orion processes, stopping...${NC}"
    for pid in $orion_processes; do
        echo "   Stopping process $pid"
        kill "$pid" 2>/dev/null
    done
    sleep 2
    
    # Force kill any stubborn processes
    orion_processes=$(ps aux | grep -E "(complete_trading_server|trading_webapp|orion_unified_streaming|test_unified_streaming)" | grep -v grep | awk '{print $2}')
    if [ ! -z "$orion_processes" ]; then
        echo -e "${YELLOW}⚠️  Force killing remaining processes...${NC}"
        for pid in $orion_processes; do
            kill -9 "$pid" 2>/dev/null
        done
    fi
fi

# Clean up any remaining PID files
echo ""
echo -e "${YELLOW}🧹 Cleaning up PID files...${NC}"
rm -f pids/*.pid

echo ""
echo -e "${GREEN}✅ All Orion services stopped!${NC}"
echo ""
echo -e "${YELLOW}📋 POST-SHUTDOWN STATUS:${NC}"
echo "   • All PID files removed"
echo "   • Log files preserved in logs/ directory"
echo "   • MongoDB data preserved"
echo "   • Ready for next startup"
echo ""
echo -e "${YELLOW}🔄 To restart the system:${NC}"
echo "   ./start_orion_with_lean_monitor_streaming.sh"