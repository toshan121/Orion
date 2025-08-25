#!/bin/bash

echo "============================================================"
echo "🚀 STARTING IB GATEWAY VERSION 981 (Matching ibapi 9.81)"
echo "============================================================"

# Stop any existing containers
docker stop ib-gateway-981 2>/dev/null || true
docker rm ib-gateway-981 2>/dev/null || true

# Run Gateway version 981 to match ibapi 9.81
docker run -d \
  --name ib-gateway-981 \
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
  -e IBC_AcceptNonBrokerageAccountWarning=yes \
  -e IBC_DismissPasswordExpiryWarning=yes \
  -e IBC_DismissNSEComplianceNotice=yes \
  -e IBC_EnableApiPort=yes \
  -e IBC_ApiPort=4002 \
  -e IBC_SocketPort=4002 \
  -e IBC_LogLevel=INFO \
  -e TZ="America/New_York" \
  ghcr.io/extrange/ibkr:981

echo "⏳ Waiting 40 seconds for Gateway to fully start..."
sleep 40

# Check if running
if docker ps | grep -q ib-gateway-981; then
    echo "✅ Container running"
    
    # Test connection
    if nc -zv localhost 7497 2>&1 | grep -q succeeded; then
        echo "✅ Port 7497 is open and ready"
    else
        echo "❌ Port 7497 not accessible"
    fi
    
    echo ""
    echo "============================================================"
    echo "📊 CONNECTION INFO"
    echo "============================================================"
    echo "Paper Trading Port: 7497 (mapped from 4002)"
    echo "VNC Interface: http://localhost:6080"
    echo "Gateway Version: 981 (matches ibapi 9.81)"
    echo "============================================================"
    
    # Show relevant logs
    echo ""
    echo "📋 API Configuration Status:"
    docker logs ib-gateway-981 2>&1 | grep -E "(API|Gateway|4002|Read-Only|version)" | tail -10
else
    echo "❌ Container not running"
    echo "Check logs: docker logs ib-gateway-981"
fi