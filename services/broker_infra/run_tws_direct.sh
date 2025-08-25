#!/bin/bash

# Direct Docker run command for TWS (not Gateway)
# Uses the pre-built image from extrange/ibkr-docker

echo "============================================================"
echo "🚀 STARTING TWS (DIRECT DOCKER RUN)"
echo "============================================================"

# Stop any existing container
docker stop orion-tws 2>/dev/null || true
docker rm orion-tws 2>/dev/null || true

# Run TWS container (not Gateway)
docker run -d \
  --name orion-tws \
  -p 7497:7497 \
  -p 6080:6080 \
  -p 8888:8888 \
  --ulimit nofile=10000 \
  -e USERNAME="toshan237" \
  -e PASSWORD="Yahoocomm12!" \
  -e GATEWAY_OR_TWS=tws \
  -e IBC_TradingMode=paper \
  -e IBC_AcceptNonBrokerageAccountWarning=yes \
  -e IBC_AcceptIncomingConnectionAction=accept \
  -e IBC_AllowBlindTrading=yes \
  -e IBC_DismissPasswordExpiryWarning=yes \
  -e IBC_DismissNSEComplianceNotice=yes \
  -e IBC_EnableApiPort=yes \
  -e IBC_ApiPort=7497 \
  -e IBC_SocketPort=7497 \
  -e IBC_ReadOnlyApi=no \
  -e IBC_AcceptConnectionsFromLocalhost=accept \
  -e IBC_LogLevel=INFO \
  -e TZ="America/New_York" \
  ghcr.io/extrange/ibkr:stable

echo "⏳ Waiting for TWS to start..."
sleep 15

# Check if container is running
if docker ps | grep -q orion-tws; then
    echo "✅ Container is running"
    
    # Wait for API port to be ready
    echo "⏳ Waiting for API port..."
    for i in {1..30}; do
        if nc -z localhost 7497 2>/dev/null; then
            echo "✅ TWS API is ready on port 7497"
            break
        fi
        echo -n "."
        sleep 2
    done
    
    echo ""
    echo "============================================================"
    echo "📊 CONNECTION INFO"
    echo "============================================================"
    echo "Paper Trading Port: 7497"
    echo "VNC Web Interface: http://localhost:6080"
    echo "Container Logs: docker logs -f orion-tws"
    echo "============================================================"
    
    # Show initial logs
    echo ""
    echo "📋 Initial logs:"
    docker logs --tail 20 orion-tws
else
    echo "❌ Container failed to start"
    echo "Check logs: docker logs orion-tws"
    exit 1
fi