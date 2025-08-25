#!/bin/bash

echo "============================================================"
echo "🚀 STARTING IB GATEWAY WITH EXPLICIT API CONFIG"
echo "============================================================"

# Stop any existing containers
docker stop ib-gateway 2>/dev/null || true
docker rm ib-gateway 2>/dev/null || true

# Run with explicit API port override
docker run -d \
  --name ib-gateway \
  -p 7497:4002 \
  -p 4002:4002 \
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
  -e IBC_OverrideTwsApiPort=4002 \
  -e IBC_ApiPort=4002 \
  -e IBC_SocketPort=4002 \
  -e IBC_MasterClientID= \
  -e IBC_LogLevel=INFO \
  -e TZ="America/New_York" \
  ghcr.io/extrange/ibkr:stable

echo "⏳ Waiting 45 seconds for Gateway to fully start and configure API..."
sleep 45

# Check if running
if docker ps | grep -q ib-gateway; then
    echo "✅ Container running"
    
    # Check inside container
    echo ""
    echo "📋 Checking internal configuration..."
    docker exec ib-gateway sh -c "cat ~/ibc/config.ini | grep -E 'OverrideTwsApiPort|ReadOnlyApi|Accept'"
    
    # Test connection
    echo ""
    if nc -zv localhost 7497 2>&1 | grep -q succeeded; then
        echo "✅ Port 7497 is open"
        
        # Try a simple Python test
        echo ""
        echo "Testing Python connection..."
        python3 -c "
import socket
s = socket.socket()
s.settimeout(2)
try:
    s.connect(('localhost', 7497))
    print('✅ Python socket connection successful')
    s.send(b'test')
except Exception as e:
    print(f'❌ Python connection failed: {e}')
finally:
    s.close()
"
    else
        echo "❌ Port 7497 not accessible"
    fi
    
    echo ""
    echo "============================================================"
    echo "📊 CONNECTION INFO"
    echo "============================================================"
    echo "Paper Trading Port: 7497"
    echo "VNC Interface: http://localhost:6080"
    echo "Container: ib-gateway"
    echo ""
    echo "To manually check API settings:"
    echo "1. Open http://localhost:6080"
    echo "2. Go to Configure → Settings → API → Settings"
    echo "3. Ensure 'Enable ActiveX and Socket Clients' is checked"
    echo "4. Socket port should be 4002"
    echo "============================================================"
else
    echo "❌ Container not running"
    echo "Check logs: docker logs ib-gateway"
fi