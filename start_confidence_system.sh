#!/bin/bash

echo "Starting Orion Confidence Monitoring System..."

# Start the main trading server
echo "Starting trading server..."
python3 complete_trading_server.py &
TRADING_PID=$!

# Wait for trading server to start
sleep 3

# Start the confidence monitoring server
echo "Starting confidence monitoring server..."
python3 confidence_monitoring_server.py &
CONFIDENCE_PID=$!

# Wait for confidence server to start
sleep 2

# Start the UI
echo "Starting confidence UI..."
python3 confidence_ui.py &
UI_PID=$!

echo "================================"
echo "All systems started!"
echo "Trading Server PID: $TRADING_PID"
echo "Confidence Server PID: $CONFIDENCE_PID"
echo "UI PID: $UI_PID"
echo "================================"
echo ""
echo "To stop all systems, run:"
echo "kill $TRADING_PID $CONFIDENCE_PID $UI_PID"
echo ""
echo "UI Features:"
echo "- Updates every 60 seconds (no tick-by-tick anxiety)"
echo "- Shows confidence zones, not P&L"
echo "- Educational insights instead of trade details"
echo "- Big red kill switch for emergencies"
echo ""
echo "Access the UI window to monitor confidence metrics."

# Wait for any process to exit
wait