#!/bin/bash

echo "=================================================="
echo "🛑 STOPPING ORION SERVERS"
echo "=================================================="

# Kill servers
echo "Stopping trading server..."
pkill -f "python.*complete_trading_server" 2>/dev/null || true

echo "Stopping confidence server..."
pkill -f "python.*confidence_monitoring_server" 2>/dev/null || true

echo "Stopping confidence UI..."
pkill -f "python.*confidence_ui" 2>/dev/null || true

# Kill from PID file if exists
if [ -f server_pids.txt ]; then
    echo "Killing PIDs from server_pids.txt..."
    while read line; do
        PID=$(echo $line | cut -d: -f2 | tr -d ' ')
        if [ ! -z "$PID" ]; then
            kill $PID 2>/dev/null || true
        fi
    done < server_pids.txt
    rm server_pids.txt
fi

echo ""
echo "✅ All servers stopped"
echo "=================================================="