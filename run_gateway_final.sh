#!/bin/bash

echo "Starting IB Gateway (proper gateway mode)..."

# Stop any existing containers
docker stop ib-gateway 2>/dev/null || true
docker rm ib-gateway 2>/dev/null || true

# Run with GATEWAY mode explicitly
docker run -d \
  --name ib-gateway \
  -p 4001:4001 \
  -p 4002:4002 \
  -p 7497:4002 \
  -p 5900:5900 \
  -p 6080:6080 \
  -e USERNAME=toshan237 \
  -e PASSWORD='Yahoocomm12!' \
  -e GATEWAY_OR_TWS=gateway \
  -e IBC_TradingMode=paper \
  -e IBC_AcceptIncomingConnectionAction=accept \
  -e IBC_AllowBlindTrading=yes \
  -e IBC_ReadOnlyApi=no \
  ghcr.io/extrange/ibkr:stable

echo "Waiting 40 seconds for Gateway to fully start..."
sleep 40

# Check if running
if docker ps | grep -q ib-gateway; then
    echo "✅ Container running"
    
    # Test connection
    if nc -zv localhost 7497 2>&1 | grep -q succeeded; then
        echo "✅ Port 7497 is open"
    else
        echo "❌ Port 7497 not accessible"
    fi
    
    echo ""
    echo "VNC Interface: http://localhost:6080"
    echo ""
    
    # Show relevant logs
    echo "Checking API status..."
    docker logs ib-gateway 2>&1 | grep -E "(API|Gateway|4002|Read-Only)" | tail -10
else
    echo "❌ Container not running"
fi